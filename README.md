# Fable

A read-aloud editor for short fiction. [Open the desk](https://fableb64030f2cd.azurewebsites.net) · [Published library](https://fableb64030f2cd.azurewebsites.net/library) · [Narrated demonstration](https://github.com/begarichandu8-cpu/comm034-fable/releases/tag/v1.0)

Try the three original drafts about a fox trying to return a light to the moon. Start with the third bar in *River*. Can you say those 21 words in one breath? Open the first-word lists, compare *Echo* and export the profiles. Repeating the batch should show three cache hits.

**Use fictional, non-sensitive text.** This anonymous demonstration stores the first filename, digest, time and derived word counts. The raw story is discarded after processing. Short passages can be identifiable from their vocabulary. Library statistics and the rate-limited publication action are public. There is no per-person isolation or guarantee of availability.

## Run on a workstation

Use Python 3.12 in a virtual environment. From the repository root run

```sh
python -m pip install -r requirements-local.txt
python -m unittest discover -s tests -v
python preview.py --seconds 60
```

Open http://127.0.0.1:5146. The preview uses an in-memory store and a real DuckDB database behind the same storage contract. Restarting clears the library. Omit the interval option for eight hours.

## Inspect a story

```sh
curl -F 'story=@stories/river.txt' -F show=rhythm -F show=openings http://127.0.0.1:5146/inspect
curl -X POST -H 'X-Fable: publish' http://127.0.0.1:5146/publish
curl http://127.0.0.1:5146/library.json
```

Send one UTF-8 .txt file (up to 192 KiB) per request. Repeat the show field for any combination of rhythm, terms or openings. The first read computes the whole profile. Selection controls the returned fields. The browser accepts eight stories, groups equal byte streams and shares four request slots. A competing reader gets HTTP 202 and can retry. Invalid files return 400 or 413. A publication within ten seconds of another returns 429. GET /health identifies the build, storage adapter and clock.

### Data flow

1. The HTTP function passes requests to Flask. A SHA-256 lookup reads one partition and row in the Readings table. A 90-second claim protects an unfinished calculation. A conditional batch atomically completes the profile and inserts a pending marker.
2. The timer and manual endpoint share one publisher. It scans marker key ranges, normalises the pending data and appends unseen hashes to DuckDB. Profiles remain available to the editor. A version check protects the compressed database in the private shelf container. Only a successful swap acknowledges pending work.
3. Each library request reads one snapshot into a temporary directory and runs the SQL in shelf.sql. The transfer is logically incremental. Snapshot reads and writes scale with the entire database. For a large collection use partitioned facts and cached rollups. Word leaderboards aggregate only the retained per-file leaders. Sentence segmentation is heuristic. Dialogue and abbreviations can mislead it.

## Deploy to an isolated Azure subscription

Use Terraform 1.9 or above (tested with 1.12.2), Azure CLI, Python with pip and a POSIX shell. Sign in interactively and verify the target first. Select a region with Linux Python 3.12 Flex Consumption capacity. The deployer needs resource creation, package deployment and role assignment rights. Register Microsoft.Web, Microsoft.Storage and Microsoft.ManagedIdentity. Usage can incur costs. Work outside shared or synced directories. Never publish the state, saved plans or credentials.

```sh
az account show --query '{name:name, id:id}'
export TF_VAR_subscription_id="$(az account show --query id -o tsv)"
cd infra
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -out=release.tfplan
terraform apply release.tfplan
terraform output -raw url
```

The group and location default to rg-fable-study and uksouth. Override with TF_VAR_group and TF_VAR_location for a separate environment. Use a new group. The host module sets the clock and system identity. The shelf module deploys private containers and uses an incremental ARM template for the table because a provider ACL operation used Shared Key. The removed block preserves early table installations. The warehouse schema is initialised lazily on first publication. The root module installs the Linux wheels, checks the ZIP and publishes it with Azure CLI. The first deployment may need a second apply if role propagation takes longer than the bounded retries. Use the source unchanged within an environment because editing parsing rules requires a fresh cache or schema migration.

The normal clock fires at 00:00, 08:00 and 16:00 UTC. For temporary testing, set TF_VAR_trial=true and reapply. Immediately reset it to false and apply once the two-minute trigger has fired. Verify /health. To retire a disposable environment, inspect `terraform plan -destroy` in the same workspace. After backing up any required data, `terraform destroy` removes the group and its contents. Never share the group with another project.

### Additional checks

Run `node tests/browser.cjs http://127.0.0.1:5146 build/check` with Playwright and Chromium installed. Use `python tests/trial.py http://127.0.0.1:5146` to time six alternating pairs and renamed repeats. Both checks add synthetic records. Use a disposable library. Timings include client and network overhead. They cannot identify how many workers ran.

This educational prototype was developed with generative AI assistance. See NOTICE for the infrastructure example. The demonstration combines a clean local walkthrough with live deployment evidence and synthetic narration.
