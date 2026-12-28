"""Remove the redundant connection string some Flex updates generate."""
import json
import os
import shutil
from subprocess import check_output

name = "AzureWebJobsStorage"
target = ["--subscription", os.environ["SUBSCRIPTION"], "-g", os.environ["STUDY_GROUP"],
          "-n", os.environ["APP_NAME"], "--only-show-errors"]
cmd = [shutil.which("az"), "functionapp", "config", "appsettings"]


def legacy_present():
    settings = json.loads(check_output(cmd+["list", *target, "-o", "json"]))
    config = {r["name"]: r["value"] for r in settings}
    if (config.get(name+"__credential") != "managedidentity" or
            config.get(name+"__accountName") != os.environ["APP_NAME"]):
        raise RuntimeError("Verify the managed identity storage settings.")
    return bool(config.get(name))


if legacy_present():
    check_output(cmd+["delete", *target, "--setting-names", name, "-o", "none"])
    if legacy_present():
        raise RuntimeError("Legacy host storage setting persists.")
print("Verified identity-based host storage.")
