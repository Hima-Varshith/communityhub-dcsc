# Minimal GCE deployment

The tested CommunityHub cloud setup used one Ubuntu 24.04 Compute Engine VM running the repository's Docker Compose stack. The browser reached the VM through an SSH tunnel at `http://localhost:5173`; there was no public web endpoint or domain. PostgreSQL and RabbitMQ used named Docker volumes on the VM's boot disk. Redis was an ephemeral listing cache. The demo resources were removed after the final presentation recording; the steps below recreate them.

## Cleanup record

- On December 4, 2026, the `communityhub-demo` VM and its auto-deleting 20 GB boot disk were removed. The private `dcsc-fall26-ucb-communityhub-images` bucket and dedicated `communityhub-images` service account were also removed.
- After cleanup, the project had no VM instances, persistent disks, GCS buckets, snapshots, or reserved IP addresses. The GCP project, billing link, default network/firewall rules, and Compute Engine default service account were retained.
- A final PostgreSQL dump and the one test image were saved off-cloud in the owner's ignored `backups/` folder. They are not in this public repository. Running `app.seed` on a recreated VM is sufficient for a fresh course demo.

## Resources and cost control

- GCP project: `dcsc-fall26-ucb`; zone: `us-central1-a`.
- One `e2-small` VM, 20 GB `pd-standard` boot disk, Ubuntu 24.04 LTS. Start with this size and check memory during the first build. Increase VM size only if the build or runtime cannot fit.
- Ephemeral external IP for SSH and package/image downloads. No web firewall rule; Compose binds the frontend and API to VM localhost. Keep the existing SSH firewall rule unchanged.
- No static IP, domain, HTTPS certificate, Cloud SQL, Cloud NAT, or additional VM. Stop the VM when the demo is idle; the disk continues to incur charges while stopped.
- The user reported $48.75 in promotional credit expiring August 2027. Billing is linked, but the credit balance was not independently checked via CLI. Review Billing regularly; [budget alerts do not cap spending](https://docs.cloud.google.com/billing/docs/how-to/budgets).

At published US central rates, an always-running month is roughly $16–17 for the VM, in-use external IPv4 address, and 20 GB standard disk, before egress, taxes, and any discounts. The actual bill and promotional-credit eligibility can differ. See [Compute Engine](https://cloud.google.com/products/compute/pricing/general-purpose), [external IPv4](https://cloud.google.com/vpc/pricing), and [disk](https://cloud.google.com/products/block-storage) pricing.

## Recreate the cloud demo

Run these from PowerShell on an authenticated workstation with access to project `dcsc-fall26-ucb`. `gcloud.cmd` avoids PowerShell's script-execution restriction on this machine. Creating the VM and disk can start billing. The bucket is private, uses uniform bucket-level access, and has soft delete disabled to match the tested demo configuration.

```powershell
gcloud.cmd iam service-accounts create communityhub-images --project=dcsc-fall26-ucb --display-name="CommunityHub image demo"
gcloud.cmd storage buckets create gs://dcsc-fall26-ucb-communityhub-images --project=dcsc-fall26-ucb --location=us-central1 --default-storage-class=STANDARD --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=0
gcloud.cmd storage buckets add-iam-policy-binding gs://dcsc-fall26-ucb-communityhub-images --member="serviceAccount:communityhub-images@dcsc-fall26-ucb.iam.gserviceaccount.com" --role=roles/storage.objectUser
gcloud.cmd compute instances create communityhub-demo --project=dcsc-fall26-ucb --zone=us-central1-a --machine-type=e2-small --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud --boot-disk-type=pd-standard --boot-disk-size=20GB --service-account=communityhub-images@dcsc-fall26-ucb.iam.gserviceaccount.com --scopes=cloud-platform
gcloud.cmd compute ssh communityhub-demo --project=dcsc-fall26-ucb --zone=us-central1-a
```

On the VM, follow the [official Ubuntu Docker Engine installation](https://docs.docker.com/engine/install/ubuntu/) using Docker's apt repository, including the Compose plugin. Verify `sudo docker version` and `sudo docker compose version`. Transfer an archive of the reviewed commit from the workstation so the deployed source matches the version you tested. Run in PowerShell from the repository root:

```powershell
$branch = "master"
git fetch origin $branch
git archive --format=tar.gz --output=phase5-source.tar.gz "origin/$branch"
gcloud.cmd compute scp phase5-source.tar.gz communityhub-demo:/tmp/phase5-source.tar.gz --project=dcsc-fall26-ucb --zone=us-central1-a
```

On the VM:

```bash
mkdir -p communityhub-dcsc
tar -xzf /tmp/phase5-source.tar.gz -C communityhub-dcsc
cd communityhub-dcsc
test -f .env || cp .env.example .env
chmod 600 .env
nano .env
```

Use an archive made from the pushed commit you intend to test. Keep `phase5-source.tar.gz` out of Git and remove the local transfer file after deployment. Preserve the existing `.env` when updating a VM.

Replace `POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`, `APP_SECRET`, and `DEMO_PASSWORD` with distinct, strong values. Use long random hexadecimal strings for the database, queue, and app secrets: those values are also embedded in connection URLs, so punctuation such as `@`, `/`, `:`, and `$` can break parsing or Compose interpolation. Keep `.env` off Git and use only demo accounts/data.

For optional listing images, set `GCS_BUCKET=dcsc-fall26-ucb-communityhub-images`. The bucket created above is private in `us-central1`; the VM uses `communityhub-images@dcsc-fall26-ucb.iam.gserviceaccount.com` with bucket-level `roles/storage.objectUser` and a `cloud-platform` OAuth scope. No service-account key file is needed. Leave `GCS_BUCKET` blank when running locally without GCS; listing creation still works. Redis caches listing metadata for 30 seconds by default, while every availability read and reservation decision uses PostgreSQL.

Run:

```bash
sudo docker compose --env-file .env -f compose.yaml -f compose.cloud.yaml config --quiet
sudo docker compose --env-file .env -f compose.yaml -f compose.cloud.yaml up --build -d
sudo docker compose --env-file .env -f compose.yaml -f compose.cloud.yaml ps -a
curl -fsS http://127.0.0.1:5173/api/health
```

The one-shot migration should have exited with code 0. API should be healthy; frontend, worker, and scheduler should be running. Check `sudo docker compose --env-file .env -f compose.yaml -f compose.cloud.yaml logs --tail 50 api worker scheduler` if a service fails. For a private course demo only, run `sudo docker compose --env-file .env -f compose.yaml -f compose.cloud.yaml exec api python -m app.seed`; do not seed a public or real-user deployment.

## Access and verification

In a separate PowerShell terminal on the workstation, start the tunnel and leave it open:

```powershell
gcloud.cmd compute ssh communityhub-demo --project=dcsc-fall26-ucb --zone=us-central1-a -- -N -L 5173:127.0.0.1:5173
```

Open `http://localhost:5173` and `http://localhost:5173/api/docs`. For a private seeded demo, sign in as the demo accounts and complete the listing → hold → waitlist → cancellation → offer → confirmation flow. Check the worker/scheduler logs on the VM. For an ordered restart, run `sudo docker compose --env-file .env -f compose.yaml -f compose.cloud.yaml down` and then `sudo docker compose --env-file .env -f compose.yaml -f compose.cloud.yaml up -d --wait`; named database and queue volumes remain. Verify the same listing and reservation state remains. Avoid `docker compose restart` for the whole stack: it can restart the one-shot migration before PostgreSQL is ready. The owner can add one optional JPEG, PNG, or WebP image (up to 5 MB) to a listing; the browser reads it through the API, so the bucket stays private.

If local port 5173 is already used by the workstation's Compose stack, stop that frontend or use another local port in the left side of `-L`, such as `-L 5174:127.0.0.1:5173`, then open `http://localhost:5174`.

## Backup and shutdown

Before any VM deletion or risky upgrade, create a PostgreSQL dump on the VM and copy it off the VM. Store it under the VM user's home directory because `/tmp` may be cleared when the VM stops:

```bash
sudo docker compose --env-file .env -f compose.yaml -f compose.cloud.yaml exec -T postgres pg_dump -U communityhub communityhub > ~/communityhub-backup.sql
```

Keep that file private. The boot disk persists across normal VM stops/restarts, but deleting the VM with its boot disk can erase the data. To stop compute charges when idle, run `gcloud.cmd compute instances stop communityhub-demo --project=dcsc-fall26-ucb --zone=us-central1-a` from PowerShell. The ephemeral external IP may change on restart; reconnect through `gcloud.cmd compute ssh` rather than storing the IP.

The seed command recreates the four demo accounts, six sample listings, and their example reservations on a new database. A PostgreSQL dump is needed only to recover the previous cloud database state. Uploaded GCS images must be backed up and restored separately; database rows alone do not contain the image bytes.

Copy the backup off the VM from PowerShell before deleting it:

```powershell
New-Item -ItemType Directory -Force backups | Out-Null
gcloud.cmd compute scp communityhub-demo:communityhub-backup.sql backups/communityhub-backup.sql --project=dcsc-fall26-ucb --zone=us-central1-a
```
