import argparse
import sys

from amalgamater import create_amalgamater

parser = argparse.ArgumentParser()
parser.add_argument(
    "--main",
    # nargs="+",
    help="The main file",
    required=True,
)

parsed_arguments = parser.parse_args()

try:
    amalgamater = create_amalgamater(parsed_arguments.main)
except ValueError as error:
    parser.error(str(error))

# Sources are UTF-8; without this, redirected stdout on Windows uses the locale codepage (e.g. cp1252).
sys.stdout.reconfigure(encoding="utf-8")
print(amalgamater.amalgamate(parsed_arguments.main))
