def classFactory(iface):
    from .plugin import Plugin
    return Plugin(iface)

def phaco_data(data, path_data=None, add_to_project=False):
    from .spatial import phaco_data as load
    return load(data, path_data, add_to_project)
