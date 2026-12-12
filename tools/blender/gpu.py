import bpy


def enable(scene=None):
    scene = scene or bpy.context.scene
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "HIP"
    prefs.get_devices()
    found = False

    for device in prefs.devices:
        device.use = "RX" in device.name
        found = found or device.use

    scene.cycles.device = "GPU" if found else "CPU"

    return found
