from pathlib import Path
import subprocess


SUPPORTED_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
}


def get_changed_files(repository_path):

    repository = Path(repository_path)

    result = subprocess.run(
        [
            "git",
            "diff",
            "--name-only",
            "HEAD~1",
            "HEAD",
        ],
        cwd=repository,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr.strip()
        )

    files = []

    for line in result.stdout.splitlines():

        line = line.strip()

        if not line:
            continue

        file_path = repository / line

        # Ignore README, images, models, etc.
        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        files.append(file_path)

    return files


if __name__ == "__main__":

    repository_path = (
        r"C:\Users\dmbbs"
        r"\change-impact-predictor"
        r"\TexVision-AI"
    )

    try:

        changed_files = get_changed_files(
            repository_path
        )

        print("\n===== CODE CHANGES =====\n")

        if not changed_files:

            print(
                "No supported source-code files "
                "changed in the latest commit."
            )

        else:

            for file in changed_files:
                print(file)

    except Exception as error:

        print(f"Error: {error}")