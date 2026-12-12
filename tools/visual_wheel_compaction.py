"""Model the vehicle loader's wheel cutoff and removal of repeated indices."""

import json
import re
import struct

import numpy as np

from tracks.scan.gltfscan import accessor, node_matrix


def fleet_cutoffs(heroes, vehicle):
    specs = vehicle.split('pub const specs = ', 1)[1].split('\n};', 1)[0]
    specs = [line for line in specs.splitlines() if '.name =' in line]
    axles = vehicle.split('pub const axles = ', 1)[1].split('\n};', 1)[0]
    axles = re.findall(r'\.x = ([-.\d]+), \.y = ([-.\d]+), \.z = ([-.\d]+)', axles)
    cutoffs = {}
    for line in heroes.splitlines():
        match = re.search(r'\.kind = (\d+), \.dir = "([^"]+)", \.scale = ([-.\d]+)', line)
        if not match or '.strip_lod_wheels = false' in line or '.own_art = true' in line:
            continue
        index, name = int(match[1]), match[2]
        scale = np.float32(match[3])
        bike = '.class = .bike' in specs[index]
        radius = np.float32(re.search(r'\.wheel = ([-.\d]+)', specs[index])[1]) * np.float32(1.06) / scale
        half = np.float32(0.11 if bike else 0.20) / scale
        centres = np.asarray(axles[2*index:2*index+2], dtype=np.float32) * (np.float32(1) / scale)
        if not bike:
            centres = np.concatenate((centres, centres * np.array([-1, 1, 1], dtype=np.float32)))
        cutoffs[name] = (radius, half, centres)
    return cutoffs


def count_removed(data, cutoff):
    json_end = 20 + struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:json_end])
    blob = memoryview(data)[json_end + 8:]
    radius, half, centres = cutoff
    nodes = doc.get('nodes', [])
    matrices = [node_matrix(node).astype(np.float32) for node in nodes]
    parents = {child: i for i, node in enumerate(nodes) for child in node.get('children', [])}
    removed = removed_opaque = 0

    for i, node in enumerate(nodes):
        if 'mesh' not in node:
            continue
        matrix, parent = matrices[i], parents.get(i)
        while parent is not None:
            matrix = matrices[parent] @ matrix
            parent = parents.get(parent)
        for primitive in doc['meshes'][node['mesh']]['primitives']:
            if primitive.get('mode', 4) != 4 or 'indices' not in primitive:
                continue
            pos = accessor(doc, blob, primitive['attributes']['POSITION']).astype(np.float32)
            points = np.stack([pos[:, 0] * a + pos[:, 1] * b + pos[:, 2] * c + d for a, b, c, d in matrix[:3]], axis=1)
            faces = accessor(doc, blob, primitive['indices']).reshape(-1, 3)
            a, b, c = faces.T
            retain = (a != b) & (a != c) & (b != c) & np.all(faces < len(points), axis=1)
            corners = points[faces[retain]]
            stripped = np.zeros(len(corners), dtype=bool)
            for centre in centres:
                dx, dy, dz = (corners - centre).transpose(2, 0, 1)
                inside = (np.abs(dx) <= half) & (dy * dy + dz * dz <= radius * radius)
                stripped |= np.all(inside, axis=1)
            count = len(faces) - int(retain.sum()) + int(stripped.sum())
            removed += count
            material = doc['materials'][primitive['material']] if 'material' in primitive else {}
            alpha = material.get('pbrMetallicRoughness', {}).get('baseColorFactor', [1, 1, 1, 1])[3]
            if int(np.float32(alpha) * np.float32(255)) >= 250:
                removed_opaque += count

    return {'removed': removed, 'removed_opaque': removed_opaque}


def dense_rosters(vehicles, racer_count, near_count):
    table = {(v['asset_id'], v['view'], v['requested_lod']): v for v in vehicles}
    for category in ('car', 'bike'):
        names = list(dict.fromkeys(v['asset_id'] for v in vehicles if v['class'] == category))
        for idx, player in enumerate(names):
            rivals = [names[(idx + 1 + i % max(1, len(names) - 1)) % len(names)] for i in range(racer_count - 1)]
            order = [player, *rivals]
            main = [table[name, 'main, glass within 14 m', 0 if i < near_count else 1] for i, name in enumerate(order)]
            shadow = [table[name, 'shadow', 2] for name in order if (name, 'shadow', 2) in table]
            main_saved = sum(row['removed_opaque_triangles'] for row in main)
            shadow_saved = sum(row['removed_opaque_triangles'] for row in shadow)
            yield {'player': player, 'class': category, 'main_removed': main_saved, 'shadow_removed': shadow_saved,
                   'total_removed': main_saved + shadow_saved}
