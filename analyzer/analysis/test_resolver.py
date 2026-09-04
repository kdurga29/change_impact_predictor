from import_resolver import build_module_map, resolve_import


repository = r"C:\Users\dmbbs\change-impact-predictor\TexVision-AI"

module_map = build_module_map(repository)

print("\nMODULE MAP:\n")

for module, file in module_map.items():
    print(module, "→", file)

print("\nTEST RESOLUTION:\n")

result = resolve_import(
    "from services.inference import predict",
    module_map
)

print(result)