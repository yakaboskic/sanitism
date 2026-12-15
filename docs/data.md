# Data

Where files live, and how the repository knows about the ones it doesn't hold.

## What goes in git

| Kind | Where | In git |
|---|---|---|
| Small inputs you may share | `data/` | yes |
| Results that get printed | `shared/tables/`, `shared/figures/` | yes |
| Large or restricted inputs | storage outside the repository, or a git-ignored folder | no |
| Intermediate files | wherever the runner puts them | no |

Large data is never committed. The run record holds its SHA-256, its size and its location, so a
reader knows exactly which file was used, and a colleague with access can check that they have the
same one.

## Locations

`sanitism runs record` works out where each file is and writes one of these:

| Location | Meaning |
|---|---|
| `repo:data/heights.csv` | In the repository. Anyone with a clone has it. |
| `local:data/big.tsv` | Under the project folder, but ignored by git. Only the machine that made the record is known to have it. |
| `lab-store:cohort/big.tsv` | On named storage, declared in `pipelines/roots.yaml`. |

Prefer a named root over `local:` for anything a colleague will need.

## Named storage

Declare shared storage once, with how to get access:

```yaml
# pipelines/roots.yaml
roots:
  lab-store:
    description: The lab's shared storage on the cluster.
    access: Any member of the lab group; ask the lab for an account.
```

Where it is mounted differs per machine, so that stays out of git. Set an environment variable named
after the root, in upper case with `-` as `_`:

```bash
export SANITISM_ROOT_LAB_STORE=/mnt/lab
```

A file outside the project and outside every root has no location, and `runs record` refuses to
write the record. Move the file, or declare its storage as a root.

## Restricted data

A checksum, a file name, a path and the job's parameters end up in the run record and in
`shared/evidence.json`, and the review page shows them. If a file name or a path is itself
sensitive, rename the file before the run.
