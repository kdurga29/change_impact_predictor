from pathlib import Path


def build_module_map(repository_path):

    repository = Path(repository_path)

    module_map = {}

    for file in repository.rglob("*.py"):

        relative_path = file.relative_to(repository)

        # Remove .py
        module = relative_path.with_suffix("")

        # Convert path to Python module format
        module_name = ".".join(module.parts)

        # Handle __init__.py
        if module_name.endswith(".__init__"):
            module_name = module_name[:-9]

        module_map[module_name] = file

    return module_map


def resolve_import(import_statement, module_map):

    import_statement = import_statement.strip()

    # from services.inference import predict
    if import_statement.startswith("from "):

        parts = import_statement.split()

        if len(parts) >= 2:
            module_name = parts[1]

            return module_map.get(module_name)

    # import services.inference
    if import_statement.startswith("import "):

        module_name = import_statement.replace("import ", "").split()[0]

        return module_map.get(module_name)

    return None