from pathlib import Path


SUPPORTED_EXTENSIONS = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".py"
}


def scan_repository(folder_path):
    folder = Path(folder_path)

    files = []

    for file in folder.rglob("*"):
        if file.is_file() and file.suffix in SUPPORTED_EXTENSIONS:
            files.append(file)

    return files


if __name__ == "__main__":

    folder = input("Enter repository path: ")

    files = scan_repository(folder)

    print("\nFiles found:")

    for file in files:
        print(file)