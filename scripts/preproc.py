#!/usr/bin/env python3

import io
import re
import sys
from datetime import datetime, timezone
from typing import TextIO

DEFINE_RE = re.compile(r"^#define ([a-zA-Z0-9_-]+)")
IFDEF_RE = re.compile(r"^#ifdef ([a-zA-Z0-9_-]+)")
IFNDEF_RE = re.compile(r"^#ifndef ([a-zA-Z0-9_-]+)")
INCLUDE_RE = re.compile(r"^#include ([a-zA-Z0-9./_-]+)")
HTML_OR_CSS_RE = re.compile(r"\.html|\.css$", re.IGNORECASE)
FUN_RE = re.compile(r"^fun ([a-zA-Z0-9_-]+)")
PROTO_RE = re.compile(r"^proto ([a-zA-Z0-9_-]+)")


class Preprocessor:

    defines: dict[str, bool]  # Set of defined macros
    included_files: set[str]  # Set of included files
    datatime: datetime  # Current date and time
    output: io.StringIO  # Output buffer

    def __init__(self, defines: set[str], main_filename: str | None) -> None:
        self.defines = {name: True for name in defines}
        self.included_files = {main_filename} if main_filename is not None else set()
        self.datetime = datetime.now(timezone.utc)
        self.output = io.StringIO()

    def process_file(self, file: TextIO, filename: str) -> None:
        """
        Processes a file, handling #define, #ifdef, #ifndef, #else, #endif, and #include directives.
        """
        conditional_skips: list[bool] = []
        skipped_last_line = False
        is_html = HTML_OR_CSS_RE.search(filename) is not None

        for line_number, line in enumerate(file, start=1):
            line = line.replace("__DATE__", self.datetime.strftime("%Y-%m-%dT%H:%M:%S"))
            if is_html:
                line = line.replace('"', '\\"')

            if ifdef_match := IFDEF_RE.match(line):
                if conditional_skips and conditional_skips[-1]:
                    conditional_skips.append(True)
                else:
                    conditional_skips.append(ifdef_match.group(1) not in self.defines)
                continue

            if ifndef_match := IFNDEF_RE.match(line):
                conditional_skips.append(ifndef_match.group(1) in self.defines)
                continue

            if line.startswith("#else"):
                if not conditional_skips:
                    raise ValueError("#else without matching #ifdef")
                conditional_skips[-1] = not conditional_skips[-1]
                continue

            if line.startswith("#endif"):
                if not conditional_skips:
                    raise ValueError("#endif without matching #ifdef")
                conditional_skips.pop()
                continue

            if conditional_skips and conditional_skips[-1]:
                skipped_last_line = True
                continue

            if skipped_last_line:
                self.output.write(f"// file: {filename}, line {line_number}\n")
                skipped_last_line = False

            if define_match := DEFINE_RE.match(line):
                self.defines[define_match.group(1)] = True
                continue

            if include_match := INCLUDE_RE.match(line):
                included_filename = include_match.group(1)
                if included_filename in self.included_files:
                    self.output.write(f"// file {included_filename} already included\n")
                    continue

                with open(included_filename, "r", encoding="utf-8") as included_file:
                    self.included_files.add(included_filename)
                    self.process_file(included_file, included_filename)
                continue

            self.output.write(line)

        if conditional_skips:
            raise ValueError("Unmatched #ifdef/#ifndef directives")

    def remove_extra_protos(self) -> None:
        """
        Removes "proto" declarations that are after the actual function
        definition. The compile handles that badly.
        """
        lines = self.output.getvalue().splitlines(keepends=True)
        self.output = io.StringIO()
        funs = set()
        for line in lines:
            fun_match = FUN_RE.search(line)
            if fun_match:
                funs.add(fun_match.group(1))
            else:
                proto_match = PROTO_RE.search(line)
                if proto_match:
                    if proto_match.group(1) in funs:
                        self.output.write("//")
                    else:
                        funs.add(proto_match.group(1))
            self.output.write(line)


def parse_arguments(arguments: list[str]) -> tuple[set[str], str | None]:
    defines: set[str] = set()
    filename = None
    expecting_define = False

    for argument in arguments:
        if argument == "-D":
            expecting_define = True
        elif expecting_define:
            defines.add(argument)
            expecting_define = False
        else:
            filename = argument

    return defines, filename


def main() -> int:
    defines, filename = parse_arguments(sys.argv[1:])
    preprocessor = Preprocessor(defines, filename)

    if filename is None:
        input_file = sys.stdin
    else:
        try:
            input_file = open(filename, "r", encoding="utf-8")
        except OSError as error:
            sys.stderr.write(f"Could not open file {filename}: {error}\n")
            return 1

    try:
        preprocessor.process_file(input_file, filename or "STDIN")
        preprocessor.remove_extra_protos()
        sys.stdout.write(preprocessor.output.getvalue())
    except (OSError, ValueError) as error:
        sys.stderr.write(f"{error}\n")
        return 1
    finally:
        if input_file is not sys.stdin:
            input_file.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
