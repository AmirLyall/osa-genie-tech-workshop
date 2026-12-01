"""Move a generated Genie agent definition into its bundle YAML.

`databricks bundle generate genie-space` writes the agent's settings to
resources/<key>.genie_space.yml and its curation (tables, instructions, example
queries, SQL expressions, benchmarks) to src/<key>.geniespace.json. This script
puts the curation in the YAML as `serialized_space`, so the whole agent can be
read and reviewed in one file, and removes the JSON.

Run it from the bundle folder after every generate:
    python inline_space.py pcard_review
"""
import json
import os
import sys

import yaml


class Dumper(yaml.SafeDumper):
    pass


def _str(dumper, value):
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


Dumper.add_representer(str, _str)

key = sys.argv[1] if len(sys.argv) > 1 else "pcard_review"
yml_path = os.path.join("resources", f"{key}.genie_space.yml")

with open(yml_path) as f:
    config = yaml.safe_load(f)
space = config["resources"]["genie_spaces"][key]

json_path = space.pop("file_path", None)
if json_path is None:
    sys.exit(f"{yml_path} has no file_path. Run databricks bundle generate genie-space first.")
json_path = os.path.normpath(os.path.join("resources", json_path))
with open(json_path) as f:
    definition = json.load(f)


def join_lines(value):
    # Genie stores SQL and instructions as one string per line. Join them into
    # one block per field so the YAML reads like the SQL you wrote.
    if isinstance(value, dict):
        return {k: join_lines(v) for k, v in value.items()}
    if isinstance(value, list):
        is_lines = all(isinstance(v, str) for v in value) and all(v.endswith("\n") for v in value[:-1])
        if len(value) > 1 and is_lines:
            joined = "".join(value)
            return ["\n".join(line.rstrip() for line in joined.split("\n"))]
        return [join_lines(v) for v in value]
    return value


order = ["version", "data_sources", "instructions", "benchmarks"]
definition = join_lines(definition)
space["serialized_space"] = {k: definition[k] for k in order if k in definition}
space["serialized_space"].update({k: v for k, v in definition.items() if k not in order})

with open(yml_path, "w") as f:
    yaml.dump(config, f, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000)
os.remove(json_path)
print(f"Wrote the curated agent to {yml_path} and removed {json_path}")
