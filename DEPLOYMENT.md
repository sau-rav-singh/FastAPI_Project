# Personal Oracle Cloud deployment

This guide deploys Task CRUD and Quick Notes on one Ubuntu
`VM.Standard.E2.1.Micro` VM. MongoDB stays in MongoDB Atlas; the VM runs the
two FastAPI processes. The initial no-domain setup uses an SSH tunnel, so
Nginx and public web ports are not needed. These instructions assume the
repository is at `/opt/fastapi-project` and the Ubuntu login is `ubuntu`.

The workspace contains multiple FastAPI projects:
- **task-crud** - To Do task manager with JWT auth and MongoDB
- **quick-notes** - Account-based notes app with MongoDB
- **amazon** - E-commerce store with JWT auth, MongoDB, Stripe Checkout, and React UI
- **live-poll** - OJAS Live Poll with MongoDB and WebSocket broadcasts
- **chai-point** - Simple FastAPI starter service
- **pincode-lookup** - Pincode lookup API
- **swiggy-order-service** - Swiggy order service (sample data, no persistence)

This deployment guide currently includes systemd service templates for
task-crud and quick-notes only. Other projects can be deployed similarly by
creating their own systemd service files.

The micro VM has very limited memory and CPU. This is suitable for one
low-traffic personal user, not a busy public service. The app authentication
secrets are required at startup; Task CRUD has no built-in demo accounts.

## Passwords, accounts, and sign-in sessions

- **Task CRUD:** there are no default accounts. Its first registered account
  becomes the admin; later accounts are regular users while registration is
  enabled. Passwords are stored in MongoDB as salted PBKDF2-HMAC-SHA256 hashes
  (310,000 iterations), using the same shared helper as Quick Notes. Passwords
  must be 8–128 characters. There is no in-app password-change or reset feature. Login
  tokens last 30 minutes; changing a password does not revoke tokens already
  issued. Changing `TASK_CRUD_JWT_SECRET` and restarting does revoke them.
- **Quick Notes:** account passwords are stored in MongoDB as salted
  PBKDF2-HMAC-SHA256 hashes (310,000 iterations), not plaintext. Registration
  is disabled by default; enable it only through the SSH tunnel or Tailscale to
  create your account, then disable it again. Passwords must be 8–128
  characters. There is no
  in-app password-change or password-reset feature, so save the password in a
  password manager. Its login token lasts 30 days and is kept in that
  browser's local storage; sign out on any shared device.
- Keep both apps' JWT secrets different and private. Rotating either app's
  JWT secret invalidates that app's existing tokens after its restart.

## 1. Prepare and push the repository

On your computer, review the files you are about to publish. The project
`.env` files and Task CRUD's local SQLite database must not be committed.

```powershell
git status --short
git add .gitignore README.md uv.lock packages/fastapi_service_core projects/* deploy DEPLOYMENT.md
git status --short
```

Inspect the staged file list and confirm it contains no `.env`, `node_modules`,
`.venv`, or `task_crud.sqlite3` files. Then commit and push:

```powershell
git commit -m "Prepare personal apps for deployment"
git push
```

If GitHub asks for credentials, authenticate with GitHub's normal browser or
SSH setup; do not put a GitHub token in a clone URL or in this repository.

## 2. Create and secure the VM

In the OCI Console, create an Ubuntu VM with shape `VM.Standard.E2.1.Micro`,
assign a reserved public IPv4 address, and use an SSH public key. Keep the
matching private key on your computer. In the subnet's Security List or Network
Security Group, allow inbound:

- SSH (`22`) only from your current public IP.

Do **not** open `80`, `443`, `8000`, `8001`, or MongoDB's `27017` to the
internet for the no-domain setup. Oracle's network rules and the VM firewall
are separate controls; configure both. The VM shape may not be available in
every account or region.

SSH to the VM using the command shown in OCI. Then install basic tools:

```bash
sudo apt update
sudo apt install -y git curl ufw
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from YOUR_PUBLIC_IP to any port 22 proto tcp
sudo ufw enable
```

Replace `YOUR_PUBLIC_IP` with the same public IP you allowed in OCI.

## 3. Create MongoDB and app credentials

Create a MongoDB Atlas cluster and a **database user** that can read and write
only the app database you will use (`personal_apps`). In Atlas Network Access,
allow only the VM's public IP. Copy the Atlas connection URI; do not use
`0.0.0.0/0` as the permanent allowlist. The Atlas database password is not
your app login password or either app's JWT secret.

On the VM, generate two different signing secrets:

```bash
openssl rand -hex 32
openssl rand -hex 32
```

Choose a strong, unique password for each app and save them in your password
manager. Task CRUD requires at least 12 characters; Quick Notes accepts 8–128.
If the Atlas password includes punctuation, URL-encode it in the connection
URI; Atlas can generate a URI with the encoding applied.

## 4. Clone and install only these two apps

For a public GitHub repository:

```bash
sudo mkdir -p /opt/fastapi-project
sudo chown ubuntu:ubuntu /opt/fastapi-project
git clone https://github.com/OWNER/FastAPI_Project.git /opt/fastapi-project
cd /opt/fastapi-project
```

For a private repository, use a read-only deploy key; do not copy your
computer's private SSH key to the VM.

The local Task CRUD SQLite file is ignored by Git, so a fresh clone will not
include your existing tasks. If you want to migrate those tasks, securely copy
that SQLite file to the VM **before the first authenticated `/tasks` request**.
The one-time migration preserves each task's old owner name, so use that exact
name for the first Task CRUD account or the migrated tasks will not appear
under your account.

Install `uv` for the Ubuntu account and Python required by the repository:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source "$HOME/.local/bin/env"
uv python install 3.15
uv sync --package task-crud --package quick-notes --no-dev
```

For deploying other projects, replace the package names with the appropriate project
(e.g., `--package amazon`, `--package live-poll`, etc.). All projects share the
`fastapi-service-core` package which is installed automatically.

The lockfile currently requires Python 3.15 or newer. If `uv python install
3.15` fails for your VM architecture, stop and resolve Python compatibility
before changing the project's Python requirement; don't silently run it on an
older system Python.

## 5. Configure secrets without committing them

For task-crud and quick-notes, copy the templates and configure them:

```bash
cp projects/quick_notes/.env.example projects/quick_notes/.env
cp projects/task_crud/.env.example projects/task_crud/.env
nano projects/quick_notes/.env
nano projects/task_crud/.env
chmod 600 projects/quick_notes/.env projects/task_crud/.env
```

For other projects that need MongoDB (amazon, live-poll), copy their `.env.example`
files if available and configure them similarly:

```bash
cp projects/amazon/.env.example projects/amazon/.env  # if deploying amazon
cp projects/live_poll/.env.example projects/live_poll/.env  # if deploying live-poll
```

In each file set `MONGO_URI` to the Atlas URI. You can use the same database
name (e.g., `personal_apps`) or separate databases for each app. Replace each
app's JWT placeholder with a different value from the `openssl` commands.
Keep `TASK_CRUD_REGISTRATION_ENABLED=false` for now; no application password
is stored in any `.env` file.

Keep registration disabled for both apps initially. In step 7, temporarily
enable it while connected through the SSH tunnel or Tailscale, create your
accounts, then disable registration and restart both apps. The first Task
CRUD account becomes the admin. Both connections are encrypted even though
the browser uses an HTTP URL.

The files are ignored by Git, but still check `git status --short` before
committing future changes. Never paste these secrets into GitHub, screenshots,
or chat.

## 6. Run the apps under systemd

The repository includes service templates for task-crud and quick-notes. They
run as the unprivileged Ubuntu account and bind only to localhost:

```bash
sudo cp deploy/systemd/task-crud.service /etc/systemd/system/
sudo cp deploy/systemd/quick-notes.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now task-crud quick-notes
sudo systemctl status task-crud quick-notes
```

To deploy other projects, create similar systemd service files in
`deploy/systemd/` with appropriate project names, ports, and commands.
For example, for amazon on port 8002:

```ini
[Unit]
Description=Amazon FastAPI service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/opt/fastapi-project
Environment=HOST=127.0.0.1
Environment=PORT=8002
Environment=RELOAD=false
ExecStart=/home/ubuntu/.local/bin/uv run --no-sync --project /opt/fastapi-project/projects/amazon amazon
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Check startup errors with:

```bash
sudo journalctl -u task-crud -n 50 --no-pager
sudo journalctl -u quick-notes -n 50 --no-pager
sudo journalctl -u amazon -n 50 --no-pager  # if deploying amazon
```

The API health checks should work locally on the VM:

```bash
curl http://127.0.0.1:8000/health  # task-crud
curl http://127.0.0.1:8001/health  # quick-notes
curl http://127.0.0.1:8002/health  # amazon (if deployed)
```

All should report a healthy service. If not, check the relevant `.env`,
Atlas IP allowlist, URI, and database password before continuing.

## 7. Connect to the apps (no domain required)

### Computer access through SSH

From your computer, open an SSH tunnel and leave that terminal running:

```bash
ssh -L 8000:127.0.0.1:8000 -L 8001:127.0.0.1:8001 ubuntu@VM_PUBLIC_IP
```

If deploying additional projects, add more port forwards (e.g., `-L 8002:127.0.0.1:8002` for amazon).

On your computer, open `http://127.0.0.1:8000` for Task CRUD and
`http://127.0.0.1:8001` for Quick Notes. These are local browser URLs; SSH
encrypts the connection to the VM. Do not open the application ports in OCI
or UFW.

### Mobile browser access through Tailscale

An SSH tunnel on your computer does not automatically make the apps reachable
from your phone. For private mobile access without a domain, install Tailscale
on the VM and your phone, and sign both into your personal tailnet:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
tailscale ip -4
```

Authorize the VM using the link printed by `tailscale up`. Install the Tailscale
mobile app on your phone, sign into the same account, and connect it. Record
the VM's Tailscale IPv4 address printed by `tailscale ip -4` (it starts with
`100.`).

On the VM, edit the installed systemd files and change `HOST=127.0.0.1` to
`HOST=100.76.197.23` (your Tailscale IP). Then allow the app
ports only on the Tailscale network interface and restart the services:

```bash
sudo nano /etc/systemd/system/task-crud.service
sudo nano /etc/systemd/system/quick-notes.service
sudo ufw allow in on tailscale0 to any port 8000 proto tcp
sudo ufw allow in on tailscale0 to any port 8001 proto tcp
sudo systemctl daemon-reload
sudo systemctl restart task-crud quick-notes
```

For additional projects, edit their systemd files and allow their ports similarly.

Keep ports `8000` and `8001` closed in OCI. On your phone, connect Tailscale
and open `http://YOUR_TAILSCALE_IP:8000` for Task CRUD or
`http://YOUR_TAILSCALE_IP:8001` for Quick Notes. Tailscale encrypts traffic
between your authorized devices; the apps are still not public websites. Use
only devices you trust and keep Tailscale connected while browsing.

To create your first accounts, edit both `.env` files on the VM and temporarily
set `QUICK_NOTES_REGISTRATION_ENABLED=true` and
`TASK_CRUD_REGISTRATION_ENABLED=true`. Restart both services and register
through the SSH tunnel or Tailscale. The first Task CRUD account becomes its
admin. Then set both flags back to `false` and restart both services.

### Later, when you have a domain

Create DNS `A` records for each app (e.g., `tasks`, `notes`, `shop`, `poll`)
pointing to the VM's public IP. Open ports `80` and `443` in both OCI and UFW.
In `deploy/nginx/fastapi-project.conf.example`, replace the example hostnames
with yours and add server blocks for additional projects:

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo apt install -y nginx certbot python3-certbot-nginx
sudo cp deploy/nginx/fastapi-project.conf.example /etc/nginx/sites-available/fastapi-project
sudo ln -s /etc/nginx/sites-available/fastapi-project /etc/nginx/sites-enabled/fastapi-project
sudo nginx -t
sudo systemctl reload nginx
sudo certbot --nginx -d tasks.YOURDOMAIN -d notes.YOURDOMAIN -d shop.YOURDOMAIN
```

Then use `https://tasks.YOURDOMAIN`, `https://notes.YOURDOMAIN`, etc. Keep
ports `8000`, `8001`, `8002`, and `27017` closed publicly.

## 8. Auto-deployment with GitHub Actions (optional)

To automatically deploy on push to main branch, set up GitHub Actions:

### Required GitHub Secrets

Go to your repository Settings → Secrets and variables → Actions, add:

- `VM_HOST` - Your VM's public IP address
- `VM_USERNAME` - SSH username (e.g., `ubuntu`)
- `SSH_PRIVATE_KEY` - Your SSH private key (the one matching the public key you added to the VM)
- `SSH_PORT` - SSH port (default `22`, optional)

**Important**: The SSH private key must be the same key you used when creating the VM. Do not use your personal SSH key if it has other uses; create a dedicated deploy key instead.

### Setup deploy key on VM (recommended)

On your computer, generate a dedicated SSH key for deployments:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/fastapi_deploy -C "github-deploy"
```

Add the public key to the VM's `~/.ssh/authorized_keys`:

```bash
cat ~/.ssh/fastapi_deploy.pub | ssh ubuntu@VM_PUBLIC_IP "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

Copy the private key content (`~/.ssh/fastapi_deploy`) and add it as `SSH_PRIVATE_KEY` in GitHub secrets.

### Workflow behavior

The workflow (`.github/workflows/deploy.yml`) will:
1. Trigger on push to `main` branch
2. SSH into your VM
3. Pull latest changes
4. Sync dependencies for task-crud and quick-notes
5. Restart both services

To deploy additional projects, edit the workflow and add them to the `uv sync` and `systemctl restart` commands.

### Manual trigger

You can also trigger deployment manually from GitHub Actions tab using "Run workflow" button.

## 9. Routine updates and backups

For manual updates: test and push from your computer, SSH to the VM, then run:

```bash
cd /opt/fastapi-project
git pull --ff-only
uv sync --package task-crud --package quick-notes --no-dev
sudo systemctl restart task-crud quick-notes
sudo systemctl status task-crud quick-notes
```

For additional deployed projects, include them in the sync and restart commands:

```bash
uv sync --package task-crud --package quick-notes --package amazon --package live-poll --no-dev
sudo systemctl restart task-crud quick-notes amazon live-poll
```

**Note for Amazon**: If deploying the Amazon project, you need to build the React
frontend on the VM or your computer before syncing. On the VM:

```bash
cd /opt/fastapi-project/projects/amazon/frontend
npm ci
npm run build
```

The build writes static assets to `projects/amazon/src/amazon/static`, which
FastAPI serves automatically.

The `.env` files and MongoDB data are not replaced by `git pull`. Back up
MongoDB data separately before updates that change stored data; the checked-in
SQLite file is not a production backup. On this small VM, check disk and memory
regularly with `df -h` and `free -h`. If it runs out of memory or starts
swapping heavily, stop adding services and resize or move to a larger VM.
