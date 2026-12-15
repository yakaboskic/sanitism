# Bring your data

![Small files live in the repository. Large files stay on lab storage, and the repository keeps their SHA-256 fingerprint.](../site/figures/data.svg)

Small files that you may share go in `data/`. Your agent never edits them. If you correct one
yourself, [ask for an update](maintain.md#when-something-changes).

Large or private files stay where they are. The project records each one's fingerprint (SHA-256),
size and place, so a colleague with access can check that they have the same file.

## Ask your agent

> The cohort is at /mnt/lab/cohort.tsv and too big for git. Use it from there.

The agent names the storage once, in `pipelines/roots.yaml`:

```yaml
roots:
  lab-store:
    description: The lab's shared storage.
    access: Any member of the lab; ask for an account.
```

Each person says where it is on their own machine:

```bash
export SANITISM_ROOT_LAB_STORE=/mnt/lab
```

## Before you use private data

File names, paths and settings are stored with each run and shown on the paper's web page. Rename a
file whose name gives something away.
