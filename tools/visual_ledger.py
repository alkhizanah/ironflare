#!/usr/bin/env python3
"""Inventory shipped Ironflare assets and compare two complete release APKs."""

import argparse
import base64
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import posixpath
import re
import struct
import subprocess
import tarfile
import zipfile


ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / 'zig-out/visual-overhaul'
PACKAGE_LIMIT = 10_000_000
DESKTOP_LIMIT = 30_000
TEXTURES = {'.etc', '.png', '.jpg', '.jpeg', '.hdr', '.r8'}
ENTRY_FIELDS = (
    'asset_id', 'entry', 'container', 'packaged_bytes', 'encoded_bytes', 'payload_bytes', 'sha256',
    'triangles', 'vertices', 'position_storage_vertices', 'draw_groups', 'node_triangles',
    'node_vertices', 'node_draw_groups', 'material_count', 'material_bindings',
    'unsupported_primitives', 'embedded_textures', 'format', 'width', 'height', 'mip_levels',
    'texture_role', 'alias_target',
)
VEHICLE_FIELDS = (
    'asset_id', 'class', 'view', 'requested_lod', 'body', 'glass', 'fork', 'wheel_detail',
    'front', 'rear', 'body_triangles', 'glass_triangles', 'fork_triangles', 'wheel_triangles',
    'triangles', 'triangles_before_compaction', 'removed_opaque_triangles', 'triangle_limit', 'status',
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def decompress(data):
    return subprocess.run(['zstd', '-dqc'], input=data, check=True, stdout=subprocess.PIPE).stdout


def dimensions(data, name):
    if data.startswith(b'DFE2'):
        width, height, levels, alpha = struct.unpack_from('<HHBB', data, 4)
        return 'ETC2 RGBA8/EAC' if alpha else 'ETC2 RGB8', width, height, levels
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        width, height, depth, color = struct.unpack_from('>IIBB', data, 16)
        names = {0: 'gray', 2: 'RGB', 3: 'palette', 4: 'gray+alpha', 6: 'RGBA'}
        return f'PNG {names[color]} {depth}-bit', width, height, 1
    if data.startswith(b'\xff\xd8'):
        stream = io.BytesIO(data)
        stream.seek(2)
        while stream.read(1) == b'\xff':
            marker = stream.read(1)[0]
            while marker == 255:
                marker = stream.read(1)[0]
            size = int.from_bytes(stream.read(2), 'big')
            if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                depth, height, width, channels = struct.unpack('>BHHB', stream.read(6))
                return f'JPEG {channels}-channel {depth}-bit', width, height, 1
            if marker in {0xD9, 0xDA} or size < 2:
                break
            stream.seek(size - 2, io.SEEK_CUR)
    if data.startswith((b'#?RADIANCE', b'#?RGBE')):
        axes = re.search(rb'(?m)^[+-]([XY]) (\d+) [+-]([XY]) (\d+)\r?$', data[:4096])
        if axes:
            size = {axes[1]: int(axes[2]), axes[3]: int(axes[4])}
            return 'Radiance RGBE', size[b'X'], size[b'Y'], 1
    if name.endswith('.r8') and len(data) == 256 * 256:
        return 'Raw R8', 256, 256, 1
    raise ValueError(f'unsupported texture format for {name}')


def texture_role(name):
    if name.startswith('assets/cars/'):
        if re.search(r'\.(mat|k\d+)\.', name):
            return 'Vehicle mask: R roughness, G metallic, B ambient occlusion'
        if '.nrm.' in name:
            return 'Vehicle RGB normal map'
    if name.startswith('assets/characters/'):
        if '.mask.' in name:
            return 'Character tint weights: R uniform, G gear, B hands/feet and selected straps'
        if '.card.' in name:
            return 'Character impostor atlas'
    if re.search(r'\.m\d+n\.', name):
        return 'Material normal override (one-based raylib material index)'
    if re.search(r'\.m\d+\.', name):
        return 'Material albedo override (one-based raylib material index)'
    return ''


def restore_geometry(data, name):
    """Undo the asset packer's DFI1/DFI2 filter as in src/client/pack.zig."""
    if data[:4] not in (b'DFI1', b'DFI2'):
        return data
    invalid = ValueError(f'invalid packed GLB for {name}')
    if len(data) < 28:
        raise invalid
    version, length, json_size, chunk = struct.unpack_from('<III4s', data, 4)
    start = 28 + json_size
    if (version != 2 or chunk != b'JSON' or json_size % 4 or not start <= length < len(data)
            or (len(data) - length) % 8
            or struct.unpack_from('<I4s', data, start - 8) != (length - start, b'BIN\0')):
        raise invalid

    restored = bytearray(data[:length])
    restored[:4] = b'glTF'
    has_padding = False
    for offset, entry in struct.iter_unpack('<II', data[length:]):
        count = entry & 0x7fffffff
        padded = entry != count
        end = offset + count * (8 if padded else 2)
        if offset % 2 or offset < start or count < 128 or end > length:
            raise invalid
        start = end
        if padded:
            if data[:4] != b'DFI2' or any(data[offset + 6 * count:end]):
                raise invalid
            has_padding = True
            for i in range(6):
                restored[offset + i:end:8] = data[offset + i:offset + 6 * count:6]
            for i in (6, 7):
                restored[offset + i:end:8] = bytes(count)
            continue

        # Indices are delta encoded in groups of 512 with separate byte planes.
        previous = 0
        for base in range(offset, end, 1024):
            size = min(512, (end - base) // 2)
            block = []
            for i in range(size):
                value = data[base + i] | (data[base + size + i] << 8)
                previous = (previous + ((value >> 1) ^ -(value & 1))) & 0xffff
                block.append(previous)
            struct.pack_into(f'<{size}H', restored, base, *block)
    if data[:4] == b'DFI2' and not has_padding:
        raise invalid
    return bytes(restored)


def glb_metadata(data, name):
    signature, version, length, json_length, chunk = struct.unpack_from('<4sIII4s', data)
    if signature != b'glTF' or version != 2 or length != len(data) or chunk != b'JSON':
        raise ValueError(f'invalid GLB header for {name}')
    json_end = 20 + json_length
    doc = json.loads(data[20:json_end])
    blob = memoryview(data)[json_end + 8:]
    accessors = doc.get('accessors', [])
    meshes = doc.get('meshes', [])
    materials = doc.get('materials', [])
    node_instances = Counter(node['mesh'] for node in doc.get('nodes', []) if 'mesh' in node)
    unique_positions = set()
    triangles = vertices = groups = node_triangles = node_vertices = node_groups = 0
    unsupported = Counter()
    bindings = []
    for index, mesh in enumerate(meshes):
        mesh_bindings = []
        for primitive in mesh['primitives']:
            mode = primitive.get('mode', 4)
            position = primitive.get('attributes', {}).get('POSITION')
            material = primitive.get('material')
            mesh_bindings.append({'mode': mode, 'material': material})
            if position is None or mode not in (4, 5, 6):
                unsupported[mode] += 1
                continue
            vertex_count = accessors[position]['count']
            corner_count = accessors[primitive['indices']]['count'] if 'indices' in primitive else vertex_count
            triangle_count = corner_count // 3 if mode == 4 else max(0, corner_count - 2)
            unique_positions.add(position)
            triangles += triangle_count
            vertices += vertex_count
            groups += 1
            if mode == 4:
                instances = node_instances[index]
                node_triangles += triangle_count * instances
                node_vertices += vertex_count * instances
                node_groups += instances
            else:
                unsupported[mode] += 1
        bindings.append({'nodes': node_instances[index], 'primitives': mesh_bindings})

    images = []
    for index, image in enumerate(doc.get('images', [])):
        metadata = {'id': index, 'mime': image.get('mimeType')}
        uri = image.get('uri', '')
        if 'bufferView' in image:
            view = doc['bufferViews'][image['bufferView']]
            start = view.get('byteOffset', 0)
            pixels = bytes(blob[start:start + view['byteLength']])
        elif uri.startswith('data:'):
            prefix, encoded = uri.split(',', 1)
            metadata['mime'] = prefix[5:].split(';')[0]
            pixels = base64.b64decode(encoded)
        else:
            metadata['uri'] = uri
            images.append(metadata)
            continue
        fmt, width, height, levels = dimensions(pixels, f'{name} image {index}')
        metadata.update(format=fmt, width=width, height=height, mip_levels=levels, payload_bytes=len(pixels), sha256=digest(pixels))
        images.append(metadata)

    return {
        'triangles': triangles, 'vertices': vertices, 'draw_groups': groups,
        'position_storage_vertices': sum(accessors[index]['count'] for index in unique_positions),
        'node_triangles': node_triangles, 'node_vertices': node_vertices, 'node_draw_groups': node_groups,
        'material_count': len(materials),
        'material_bindings': compact({'materials': materials, 'meshes': bindings, 'textures': doc.get('textures', [])}),
        'unsupported_primitives': compact(unsupported) if unsupported else '',
        'embedded_textures': compact(images) if images else '',
    }


def asset_row(entry, encoded, packaged_bytes=None, container=''):
    unwrapped = entry.removesuffix('.zst')
    asset_id = unwrapped
    payload = decompress(encoded) if unwrapped != entry else encoded
    if unwrapped.endswith('.glb'):
        payload = restore_geometry(payload, asset_id)
    row = {
        'asset_id': asset_id, 'entry': entry, 'container': container,
        'packaged_bytes': packaged_bytes, 'encoded_bytes': len(encoded),
        'payload_bytes': len(payload), 'sha256': digest(payload),
    }
    suffix = Path(unwrapped).suffix
    if suffix == '.glb':
        row.update(glb_metadata(payload, asset_id))
    elif suffix in TEXTURES:
        row['texture_role'] = texture_role(asset_id)
        if suffix == '.etc' and payload.startswith(b'DFAL'):
            transfer = payload[4:].decode()
            folder = posixpath.dirname(asset_id)
            if transfer.startswith('@'):
                folder = posixpath.dirname(folder)
                transfer = transfer[1:]
            row['alias_target'] = posixpath.normpath(posixpath.join(folder, transfer))
        else:
            fmt, width, height, levels = dimensions(payload, asset_id)
            row.update(format=fmt, width=width, height=height, mip_levels=levels)
    return row, payload


def inventory(artifact, compaction=None, cutoffs=None):
    rows = {}
    if cutoffs:
        from visual_wheel_compaction import count_removed

    def add(entry, data, packaged_bytes, container=''):
        row, payload = asset_row(entry, data, packaged_bytes, container)
        asset_id = row['asset_id']
        if asset_id in rows:
            raise ValueError(f'duplicate asset ID {asset_id}')
        rows[asset_id] = row
        if cutoffs and asset_id.startswith('assets/cars/') and asset_id.endswith(('/body.lod1.glb', '/body.lod2.glb')):
            name = asset_id.split('/')[2]
            if name in cutoffs:
                compaction[asset_id] = {**count_removed(payload, cutoffs[name]), 'asset_sha256': row['sha256']}
        if asset_id.endswith('.tar'):
            folder = asset_id.removesuffix('.tar')
            with tarfile.open(fileobj=io.BytesIO(payload), mode='r:') as archive:
                for member in archive:
                    if member.isfile():
                        add(f'{folder}/{member.name}', archive.extractfile(member).read(), None, entry)

    if artifact.is_dir():
        installed = artifact / 'share/ironflare'
        for file in sorted(installed.rglob('*')):
            if file.is_file():
                data = file.read_bytes()
                add(f'assets/{file.relative_to(installed).as_posix()}', data, len(data))
        if not rows:
            raise ValueError(f'no installed desktop assets in {installed}')
        return rows, 'desktop'

    with zipfile.ZipFile(artifact) as apk:
        for info in apk.infolist():
            if not info.is_dir():
                add(info.filename, apk.read(info), info.compress_size)

    return rows, 'android'


def resolve_aliases(rows):
    for row in rows.values():
        target = row.get('alias_target')
        if not target:
            continue
        trail = {row['asset_id']}
        while target:
            if target in trail or target not in rows:
                raise ValueError(f'unresolved texture alias {row["asset_id"]} -> {target}')
            trail.add(target)
            source = rows[target]
            target = source.get('alias_target')
        for field in ('format', 'width', 'height', 'mip_levels'):
            row[field] = source[field]


def source(path, revision):
    if revision:
        return subprocess.run(['git', 'show', f'{revision}:{path}'], cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE).stdout
    return (ROOT / path).read_text()


def fleet(revision):
    heroes = source('src/client/fleet.zig', revision).split('pub const heroes = ', 1)[1]
    specs = source('src/shared/vehicle.zig', revision).split('pub const specs = ', 1)[1].split('\n};', 1)[0]
    classes = []
    for line in specs.splitlines():
        if '.name =' in line:
            match = re.search(r'\.class\s*=\s*\.(\w+)', line)
            classes.append(match[1] if match else 'car')
    authoring = {}
    for line in heroes.splitlines():
        identity = re.search(r'\.kind\s*=\s*(\d+),\s*\.dir\s*=\s*"([^"]+)"', line)
        if identity:
            authoring[identity[2]] = {
                'class': classes[int(identity[1])], 'split': '.split = true' in line,
                'own_art': '.own_art = true' in line, 'steering_fork': '.head = vec(' in line,
            }
    if len(authoring) != len(classes):
        raise ValueError('could not match all vehicle classes to fleet IDs')
    policy = source('src/client/vehicleart.zig', revision)
    mobile_limit = int(re.search(r'const mobile_triangles = ([\d_]+);', policy)[1].replace('_', ''))
    segments = list(map(int, re.search(r'const tyre_segments = if \(assets.mobile\) (\d+) else (\d+);', policy).groups()))
    desktop_mid = re.search(r'fn setDesktopBikeMid.*?const choices =.*?\{(.*?)\n        };', policy, re.S)
    desktop_choices = re.findall(r'\.body = (\d), \.wheels = \.(\w+)', desktop_mid[1]) if desktop_mid else []
    return authoring, mobile_limit, segments, [(int(level), detail) for level, detail in desktop_choices]


def selected_mobile(parts, wheel_models, has_front, triangles, bike, limit):
    choices = []
    for wanted in range(3):
        first = 2 if wanted == 1 and choices[0] and choices[0][0] > 0 else wanted
        wheel_order = ('full', 'far') if wanted == 0 else ('far', 'full')
        candidates = (
            (level, wheels)
            for details in (wheel_order, ('tyre',))
            for level in range(first, 3)
            if parts[level]
            for wheels in details
            if (wheels, level) != ('full', 2) and (wheels != 'far' or wheel_models['far'][0])
        )
        selected = None
        for level, wheels in candidates:
            body = triangles(parts[level]) + triangles(parts[3] if level == 0 and bike else parts[4])
            if wheels == 'tyre' and not bike and not has_front:
                # The selector includes the fallback tyres even if a car has no wheel slot.
                total = body + wheel_models['tyre'][3]
            else:
                total = body + wheel_models[wheels][2]
            if total <= limit:
                selected = (level, wheels)
                break
        choices.append(choices[0] if wanted == 1 and selected is None else selected)
    return choices


def vehicle_rows(rows, platform, revision, compaction=None):
    authoring, mobile_limit, segments, desktop_choices = fleet(revision)
    compaction = compaction or {}
    mobile = platform == 'android'
    limit = mobile_limit if mobile else DESKTOP_LIMIT
    output = []
    for name, art in authoring.items():
        root = f'assets/cars/{name}/'

        def count(part, field='node_triangles'):
            return rows[root + part + '.glb'][field] if part else 0

        def present(part):
            return part if count_if_present(part) else ''

        def count_if_present(part):
            return rows.get(root + part + '.glb', {}).get('node_triangles', 0)

        bike = art['class'] == 'bike'
        wheel = 'wheelF' if bike or art['own_art'] else 'wheel'
        front = present(wheel) if art['split'] else ''
        rear = present('wheelR') if art['split'] else ''
        body = present('body')
        authored_far = art['split'] and not art['own_art'] and (bike or count(body, 'material_count') > 1)
        far_front = present(wheel + '.far') if authored_far else ''
        far_rear = present('wheelR.far') if authored_far else ''
        fork = present('fork') if bike and art['steering_fork'] and art['split'] and not art['own_art'] else ''
        glass = present('glass') if not bike else ''
        mid, far = present('body.lod1'), present('body.lod2')
        distant = present('body.lod3') if not bike and not art['own_art'] else ''
        parts = (body, mid, far, fork, glass)
        wheels = {}
        for detail, f, r in [('full', front, rear), ('far', far_front, far_rear)]:
            if not bike:
                r = (r or f) if front else ''
                f = f if front else ''
            wheel_count = (count(f) + count(r)) * (1 if bike else 2)
            wheels[detail] = (f, r, wheel_count, wheel_count)
        generated = segments[0 if mobile else 1] * 7 * 2 * (2 if bike else 4)
        wheels['tyre'] = ('procedural', 'procedural', generated if bike or front else 0, generated)
        choices = selected_mobile(parts, wheels, bool(front), count, bike, limit) if mobile else [
            (0, 'full'), (1, 'full'), (2, 'far' if far_front else 'tyre'),
        ]
        if not mobile and bike and desktop_choices:
            far_detail = 'far' if far_front and far_rear else 'tyre'
            choices[0] = (0, 'full' if front and rear else far_detail)
            choices[1] = next((
                (level, detail) for level, detail in desktop_choices
                if parts[level]
                and (detail != 'full' or (front and rear))
                and (detail != 'far' or (far_front and far_rear))
                and count(parts[level]) + (count(fork) if level == 0 else 0) + wheels[detail][2] <= limit
            ), None)
            choices[2] = (2, far_detail)

        def record(view, wanted, chosen_body, detail, glass_part, fork_part):
            f, r, wheel_count, _ = wheels[detail] if detail else ('', '', 0, 0)
            body_count, glass_count, fork_count = map(count, (chosen_body, glass_part, fork_part))
            total = body_count + glass_count + fork_count + wheel_count
            body_id = root + chosen_body + '.glb'
            reduction = compaction.get(body_id, {})
            removed = reduction.get('removed', 0)
            opaque = reduction.get('removed_opaque', 0)
            if not 0 <= opaque <= removed <= body_count:
                raise ValueError(f'invalid compaction counts for {body_id}')
            if reduction.get('asset_sha256') and reduction['asset_sha256'] != rows[body_id]['sha256']:
                raise ValueError(f'compaction source hash does not match {body_id}')
            output.append(dict(zip(VEHICLE_FIELDS, (
                name, art['class'], view, wanted, chosen_body, glass_part, fork_part, detail, f, r,
                body_count - removed, glass_count, fork_count, wheel_count, total - removed, total, opaque, limit,
                ('no mesh selected' if body else 'body missing') if not chosen_body else 'over budget' if total - removed > limit else 'within budget',
            ))))

        for wanted, choice in enumerate(choices):
            if choice is None:
                record('main, glass within 14 m', wanted, '', '', '', '')
                continue
            level, detail = choice
            active_body = next((part for part in reversed(parts[:level + 1]) if part), '') if body else ''
            active_fork = fork if level == 0 else ''
            record('main, glass within 14 m', wanted, active_body, detail, glass, active_fork)
            if not bike and glass:
                record('main, glass beyond 14 m', wanted, active_body, detail, '', active_fork)
            if wanted == 2 or (not bike and not mobile and wanted == 1):
                shadow = distant if level == 2 and distant and (not mobile or count(distant) + count(glass) <= limit) else ''
                record('shadow', wanted, shadow or active_body, '' if shadow else detail, '', active_fork)
            if level == 2 and distant and (not mobile or count(distant) + count(glass) <= limit):
                record('tiny projected body', wanted, distant, '', glass, '')
        wreck_body = (parts[choices[1][0]] if choices[1] else '') if mobile else mid or body
        record('wreck', 1, wreck_body, '', '', '')
    return output


def compare(old, new, reasons):
    changes = []
    for asset_id in sorted(old.keys() | new.keys()):
        before, after = old.get(asset_id, {}), new.get(asset_id, {})
        fields = [field for field in ENTRY_FIELDS[1:] if before.get(field) != after.get(field)]
        if not fields:
            continue
        changes.append({
            'asset_id': asset_id,
            'change': 'added' if not before else 'removed' if not after else 'modified',
            'changed_fields': ', '.join(fields),
            'justification': reasons.get(asset_id, ''),
            **{f'old_{field}': before.get(field) for field in ENTRY_FIELDS[1:]},
            **{f'new_{field}': after.get(field) for field in ENTRY_FIELDS[1:]},
        })
    return changes


def write_csv(path, rows, fields):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)


def summarize(path, rows, platform, vehicles, revision):
    findings = [v for v in vehicles if v['status'] != 'within budget']
    limits = {}
    for item in findings:
        limits.setdefault(item['asset_id'], []).append({key: item[key] for key in (
            'view', 'requested_lod', 'triangles', 'triangle_limit', 'status',
        )})
    group_bytes = Counter()
    for row in rows.values():
        if row['packaged_bytes'] is not None:
            parts = row['entry'].split('/')
            group = '/'.join(parts[:2]) if parts[0] == 'assets' else parts[0]
            group_bytes[group] += row['packaged_bytes']
    pkg_bytes = sum(group_bytes.values())
    return {
        'artifact': str(path), 'source_revision': revision or 'working checkout', 'platform': platform,
        'artifact_bytes': path.stat().st_size if path.is_file() else None,
        'artifact_sha256': digest(path.read_bytes()) if path.is_file() else None,
        'physical_entries': sum(not v['container'] for v in rows.values()),
        'archive_members': sum(bool(v['container']) for v in rows.values()),
        'total_packaged_entry_bytes': pkg_bytes,
        'packaged_entry_bytes_by_group': dict(group_bytes),
        'glb_models': sum('triangles' in v for v in rows.values()),
        'glb_exported_triangles': sum(v.get('triangles', 0) for v in rows.values()),
        'glb_exported_vertices': sum(v.get('vertices', 0) for v in rows.values()),
        'glb_primitive_groups': sum(v.get('draw_groups', 0) for v in rows.values()),
        'textures': dict(Counter(v['format'] for v in rows.values() if 'format' in v)),
        'embedded_textures': sum(len(json.loads(v['embedded_textures'])) for v in rows.values() if v.get('embedded_textures')),
        'vehicle_pass_rows': len(vehicles),
        'vehicle_max_triangles': max(v['triangles'] for v in vehicles),
        'vehicle_triangle_budget_exceptions': limits,
    }


def record_artifact(artifact, revision, output, label, compaction, model_compaction=False):
    cutoffs = None
    if model_compaction:
        from visual_wheel_compaction import dense_rosters, fleet_cutoffs

        cutoffs = fleet_cutoffs(source('src/client/fleet.zig', revision), source('src/shared/vehicle.zig', revision))
        compaction = {}
    rows, platform = inventory(artifact, compaction, cutoffs)
    resolve_aliases(rows)
    vehicles = vehicle_rows(rows, platform, revision, compaction)
    write_csv(output / f'{label}-entries.csv', (rows[key] for key in sorted(rows)), ENTRY_FIELDS)
    write_csv(output / f'{label}-vehicles.csv', vehicles, VEHICLE_FIELDS)
    if model_compaction:
        race = source('src/shared/race.zig', revision)
        art = source('src/client/vehicleart.zig', revision)
        racers = int(re.search(r'pub const racer_count = (\d+);', race)[1])
        near = int(re.search(r'pub var near_cap: usize = (\d+);', art)[1])
        write_csv(output / f'{label}-dense-rosters.csv', dense_rosters(vehicles, racers, near),
                  ('player', 'class', 'main_removed', 'shadow_removed', 'total_removed'))
        (output / f'{label}-compaction.json').write_text(json.dumps(compaction, indent=2) + '\n', encoding='utf-8')
    return rows, vehicles, summarize(artifact, rows, platform, vehicles, revision)


def overhaul_justifications(asset_ids):
    reasons = {}
    for asset in asset_ids:
        if asset.startswith(('assets/cars/gsxr/', 'assets/cars/fz16/')) and asset.endswith('/body.lod1.glb'):
            reasons[asset] = 'Reduce the existing mid body using the repository meshoptimizer with locked borders and attribute weights. Preserve vertex attributes, materials, draw groups, and authored far-wheel detail while honoring the desktop triangle budget.'
        elif asset.startswith('assets/characters/') and asset.endswith('.glb'):
            reasons[asset] = 'Bake the existing equipment-tint mask into spare COLOR_0 alpha so the shader can distinguish hard gear from matte cloth. Preserve geometry, material bindings, and texture dimensions.'
        elif asset.startswith('assets/pvs/') and asset.endswith('.bin'):
            reasons[asset] = 'Regenerate a stale visibility table against the current collision registry. The unchanged original client regenerates the updated table byte for byte. The old packaged table failed the runtime collision signature check.'
        elif asset == 'assets/textures/ground.png':
            reasons[asset] = 'Rebake sand with lower ripple contrast and irregular calm patches using the existing atlas dimensions and format.'
        elif asset == 'lib/arm64-v8a/libmain.so':
            reasons[asset] = 'Rebuild the Android client with revised lighting, materials, effects, map definitions, and vehicle index compaction.'
    return reasons


def compare_vehicle_rows(before, after):
    keys = ('asset_id', 'view', 'requested_lod')
    fields = [key for key in VEHICLE_FIELDS if key not in keys]
    old, new = ({tuple(row[key] for key in keys): row for row in vehicles} for vehicles in (before, after))
    changes = []
    for key in sorted(old.keys() | new.keys()):
        previous, current = old.get(key, {}), new.get(key, {})
        if previous == current:
            continue
        changes.append({
            **dict(zip(keys, key)),
            **{f'old_{field}': previous.get(field) for field in fields},
            **{f'new_{field}': current.get(field) for field in fields},
        })
    paired = tuple(f'{side}_{field}' for side in ('old', 'new') for field in fields)
    return changes, keys + paired


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', nargs='?', type=Path, help='original APK or installed desktop prefix')
    parser.add_argument('final', nargs='?', type=Path, help='comparable final APK or installed desktop prefix')
    parser.add_argument('--baseline-revision', help='Git revision for the original vehicle roster and limits')
    parser.add_argument('--final-revision', help='Git revision for the final vehicle roster and limits')
    parser.add_argument('--justifications', type=Path, help='JSON object keyed by asset_id with reasons for changing assets')
    parser.add_argument('--explain-visual-overhaul', action='store_true', help='include reasons for the known visual overhaul changes')
    parser.add_argument('--baseline-compaction', type=Path, help='optional baseline wheel-LOD compaction counts by GLB asset_id')
    parser.add_argument('--final-compaction', type=Path, help='optional final wheel-LOD compaction counts by GLB asset_id')
    parser.add_argument('--model-wheel-compaction', action='store_true', help='derive final wheel-LOD compaction from shipped models (requires NumPy)')
    parser.add_argument('-o', '--output', type=Path, default=WORK / 'ledger')
    args = parser.parse_args()
    if args.model_wheel_compaction and (not args.final or args.final_compaction):
        parser.error('--model-wheel-compaction requires a final artifact and replaces --final-compaction')

    if args.baseline is None:
        preserved = Path((WORK / 'baseline.path').read_text().strip())
        args.baseline = preserved / 'ironflare.apk'
        args.baseline_revision = args.baseline_revision or (preserved / 'revision').read_text().strip()
    args.output.mkdir(parents=True, exist_ok=True)
    original_compaction = json.loads(args.baseline_compaction.read_text()) if args.baseline_compaction else None
    final_compaction = json.loads(args.final_compaction.read_text()) if args.final_compaction else None
    old, original_vehicles, original = record_artifact(args.baseline, args.baseline_revision, args.output, 'original', original_compaction)
    report = {'original': original}
    if args.final:
        new, final_vehicles, final = record_artifact(args.final, args.final_revision, args.output, 'final', final_compaction, args.model_wheel_compaction)
        if original['platform'] != final['platform']:
            parser.error('compare two APKs or two desktop installations')
        report['final'] = final
        reasons = overhaul_justifications(old.keys() | new.keys()) if args.explain_visual_overhaul else {}
        if args.justifications:
            reasons.update(json.loads(args.justifications.read_text()))
        changes = compare(old, new, reasons)
        diff_fields = tuple(f'{which}_{field}' for which in ('old', 'new') for field in ENTRY_FIELDS[1:])
        write_csv(args.output / 'changes.csv', changes, ('asset_id', 'change', 'changed_fields', 'justification', *diff_fields))
        vehicle_changes, vehicle_fields = compare_vehicle_rows(original_vehicles, final_vehicles)
        write_csv(args.output / 'vehicle-changes.csv', vehicle_changes, vehicle_fields)
        extra = {
            field: [asset for asset in sorted(new) if new[asset].get(field, 0) > old.get(asset, {}).get(field, 0)]
            for field in ('triangles', 'vertices', 'draw_groups', 'node_triangles', 'node_draw_groups')
        }
        comparison = {
            'entries_changed': len(changes),
            'vehicle_pass_rows_changed': len(vehicle_changes),
            'entries_with_increases': extra,
            'exported_triangle_budget_pass': not extra['triangles'],
            'exported_triangles_delta': final['glb_exported_triangles'] - original['glb_exported_triangles'],
            'exported_vertices_delta': final['glb_exported_vertices'] - original['glb_exported_vertices'],
        }
        if original['platform'] == 'android':
            growth = final['artifact_bytes'] - original['artifact_bytes']
            comparison.update(apk_bytes_delta=growth, apk_growth_limit_bytes=PACKAGE_LIMIT, apk_budget_pass=growth <= PACKAGE_LIMIT)
        report['comparison'] = comparison
    report['method'] = [
        'Top-level APK packaged bytes use the ZIP compressed data length. Whole APK size includes headers, ZIP directory and signing data.',
        'Entries ending in .zst use an ID without the wrapper suffix. encoded_bytes excludes ZIP compression and payload_bytes excludes both ZIP and zstd. SHA-256 covers the payload.',
        'Members of a compressed TAR have individual payload bytes and no individual compressed size. The exact packaged size is in the parent archive row.',
        'Texture mip counts describe supplied files. The engine can generate more levels at load time. Aliases report the resolved target format and retain their own file bytes.',
        'GLB exported counts count each triangle primitive definition once. Vertex counts sum POSITION accessors by primitive. position_storage_vertices counts each separate accessor once.',
        'GLB node counts mirror raylib before engine merges and instancing. Draw groups describe authored triangle primitives and raylib-loaded mesh instances. They are not measured draw calls.',
        'Vehicle totals model stock client body, wheels, fork, and visible glass, including all axle instances and procedural tyre triangles. When compaction counts are supplied, totals exclude removed indices and retain the original geometry counts for LOD selection.',
        'Vehicle rows exclude riders, effects, other passes and dynamic rank/size selection. Each row is a modeled geometry total for one pass. Glass within 14 m uses the complete closed-window mesh.',
        'Dense race estimates use the game roster, four nearest vehicles by default, and the shadow choice for each racer. Opaque triangle savings reflect vehicle parts submitted by the renderer. Measurements depend on which vehicles are actually visible and cast shadows.',
        'World terrain, generated scene geometry, dynamic material batching, effects and matched gameplay draw submissions require separate in-engine validation.',
    ]
    (args.output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(f'Wrote {args.output / "summary.json"}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
