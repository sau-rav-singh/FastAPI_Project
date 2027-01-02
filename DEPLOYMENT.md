# Oracle Cloud Deployment Guide

This guide publishes **Quick Notes** and **Task CRUD** on one Ubuntu Oracle
Cloud VM. Quick Notes remains at `/`, Task CRUD is at `/tasks/`, and both
FastAPI services stay bound to localhost:

```text
Browser
  |
  | HTTPS port 443
  v
Nginx
  |-- /       --> 127.0.0.1:8001  (Quick Notes)
  `-- /tasks/ --> 127.0.0.1:8000  (Task CRUD)
```

MongoDB data is stored in MongoDB Atlas. Neither app port is exposed publicly.
The examples use `80.225.217.198.nip.io`; replace the public IP and hostname
with the values for your VM.

## 1. Prepare the Oracle Cloud VM

Create an `VM.Standard.E2.1.Micro` Ubuntu VM, add an SSH public key, and assign
or reserve a public IPv4 address. In the OCI network security rules, allow:

- TCP `22` only from your current public IP
- TCP `80` from `0.0.0.0/0`
- TCP `443` from `0.0.0.0/0`

Do not open TCP `8000`, `8001`, or MongoDB port `27017` in OCI. SSH to the VM
and install the base packages:

```bash
sudo apt update
sudo apt install -y git curl ufw nginx certbot python3-certbot-nginx
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from YOUR_PUBLIC_IP to any port 22 proto tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

Replace `YOUR_PUBLIC_IP` with the public IP used by your computer.

Verify DNS for a nip.io hostname:

```bash
nslookup 80.225.217.198.nip.io 1.1.1.1
```

The answer must include `80.225.217.198`. For a production domain, create its
DNS `A` record and use that domain in place of the nip.io hostname below.

## 2. Create Atlas credentials

Create a MongoDB Atlas cluster and a database user with read/write access to
the `personal_apps` database. In Atlas Network Access, allow the VM's public
IPv4 address rather than `0.0.0.0/0`.

Generate separate signing secrets:

```bash
openssl rand -hex 32
openssl rand -hex 32
```

Keep these secrets private and different from each other. Save strong app
passwords in a password manager.

## 3. Clone and install the repository

For a public repository:

```bash
sudo mkdir -p /opt/fastapi-project
sudo chown ubuntu:ubuntu /opt/fastapi-project
git clone https://github.com/OWNER/FastAPI_Project.git /opt/fastapi-project
cd /opt/fastapi-project
```

For a private repository, use a read-only deploy key and never copy a personal
private key onto the VM.

Install `uv` and the required Python:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source "$HOME/.local/bin/env"
uv python install 3.15
uv sync --package task-crud --package quick-notes --no-dev
```

The repository lockfile requires Python 3.15 or newer. If it cannot be
installed for the VM architecture, stop and resolve Python compatibility.

## 4. Configure app secrets

```bash
cp projects/quick_notes/.env.example projects/quick_notes/.env
cp projects/task_crud/.env.example projects/task_crud/.env
nano projects/quick_notes/.env
nano projects/task_crud/.env
chmod 600 projects/quick_notes/.env projects/task_crud/.env
```

Set each app's `MONGO_URI` and JWT secret. Configure any URI punctuation safely
for the MongoDB driver. Keep registration disabled while initially deploying:

```text
QUICK_NOTES_REGISTRATION_ENABLED=false
TASK_CRUD_REGISTRATION_ENABLED=false
```

Task CRUD's first registered account becomes admin. Quick Notes passwords are
stored as salted PBKDF2-HMAC-SHA256 hashes and must be 8-128 characters.

The `.env` files are ignored by Git. Never commit, screenshot, or paste their
contents into chat.

## 5. Start the apps with systemd

Install and enable the checked-in service templates:

```bash
sudo cp deploy/systemd/task-crud.service /etc/systemd/system/
sudo cp deploy/systemd/quick-notes.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now task-crud quick-notes
sudo systemctl status task-crud quick-notes --no-pager
```

Both services bind to `127.0.0.1` and are not publicly reachable on their own.
Verify them locally:

```bash
curl -i http://127.0.0.1:8000/health
curl -i http://127.0.0.1:8001/health
ss -tlnp | grep -E ':8000|:8001'
```

Check startup logs if a health check fails:

```bash
sudo journalctl -u task-crud -n 50 --no-pager
sudo journalctl -u quick-notes -n 50 --no-pager
```

## 6. Configure one Nginx server for both apps

Remove legacy Apache or other services that own ports `80` or `443`.

For the Ubuntu layout, create `/etc/nginx/sites-available/nip-proxy`:

```nginx
server {
    listen 80;
    server_name 80.225.217.198.nip.io;

    location = /tasks {
        return 301 /tasks/;
    }

    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /tasks/static/ {
        proxy_pass http://127.0.0.1:8000/static/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /tasks/ {
        proxy_pass http://127.0.0.1:8000/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Prefix /tasks;
        proxy_set_header Accept-Encoding "";

        sub_filter 'href="/static/' 'href="/tasks/static/';
        sub_filter 'src="/static/' 'src="/tasks/static/';
        sub_filter_once off;
    }
}
```

Keep the `sub_filter` directives inside `location /tasks/`. Nginx already
rewrites `text/html` with `sub_filter_types` by default.

For a real domain, replace `80.225.217.198.nip.io` with its DNS hostname.

Enable and validate the site:

```bash
sudo cp /etc/nginx/sites-available/nip-proxy /etc/nginx/sites-available/nip-proxy.bak.$(date +%s)
sudo ln -sf /etc/nginx/sites-available/nip-proxy /etc/nginx/sites-enabled/nip-proxy
sudo nginx -t
sudo systemctl reload nginx
```

If a default site also listens for `_`, remove or disable it when it conflicts
with the intended hostname.

## 7. Obtain HTTPS with Certbot

```bash
sudo certbot --nginx \
  -d 80.225.217.198.nip.io \
  --non-interactive \
  --agree-tos \
  -m YOUR_EMAIL
```

Use `-d YOUR_DOMAIN` for a real domain. Certbot updates Nginx to listen on port
`443` and adds certificate renewal configuration.

Verify HTTPS endpoints and asset rewriting:

```bash
curl -I -s https://80.225.217.198.nip.io/ | head -n 5
curl -I -s https://80.225.217.198.nip.io/tasks/ | head -n 5
curl -s https://80.225.217.198.nip.io/tasks/ \
  | grep -E 'styles\.css|app\.js'
curl -I -s https://80.225.217.198.nip.io/tasks/static/styles.css | head -n 5
```

Confirm Quick Notes and Task CRUD both return `200`, HTML references
`/tasks/static/styles.css` and `/tasks/static/app.js`, and the stylesheet
returns `text/css`.

Hard-refresh `/tasks/` and inspect DevTools Network. If CRUD API calls or brand
links use hardcoded `/` or `/api/...` paths in `app.js`, update them to account
for the `/tasks/` mount. `sub_filter` cannot rewrite JavaScript or link paths
inside JavaScript source.

## 8. Create account credentials

The apps should not expose public registration unless it is intentionally
enabled. To create the initial accounts, temporarily enable registration through
SSH:

```bash
ssh -L 8000:127.0.0.1:8000 -L 8001:127.0.0.1:8001 ubuntu@VM_PUBLIC_IP
```

On the VM, set the registration flags in both `.env` files to `true`, restart,
and register from the local browser URLs:

```text
http://127.0.0.1:8000
http://127.0.0.1:8001
```

Then set both flags back to `false`, restart both services, and close the SSH
terminal.

## 9. Set up GitHub Actions deployment

Create a dedicated deployment key on your computer:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/fastapi_deploy -C "github-deploy"
cat ~/.ssh/fastapi_deploy.pub | ssh ubuntu@VM_PUBLIC_IP \
  "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

In GitHub, open **Settings > Secrets and variables > Actions** and add:

| Secret | Value |
|---|---|
| `VM_HOST` | VM public IPv4 address |
| `VM_USERNAME` | `ubuntu` |
| `SSH_PRIVATE_KEY` | Private key file contents |
| `SSH_PORT` | SSH port, usually `22` |

The checked-in workflow runs on pushes to `main` and supports manual runs:

```yaml
name: Deploy to Oracle Cloud

on:
  push:
    branches: [main]
  workflow_dispatch:

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - name: Deploy to VM
        uses: appleboy/ssh-action@master
        with:
          host: ${{ secrets.VM_HOST }}
          username: ${{ secrets.VM_USERNAME }}
          key: ${{ secrets.SSH_PRIVATE_KEY }}
          port: ${{ secrets.SSH_PORT || 22 }}
          script: |
            cd /opt/fastapi-project
            git fetch origin
            git reset --hard origin/main
            uv sync --package task-crud --package quick-notes --no-dev
            sudo systemctl restart task-crud quick-notes
            sudo systemctl status task-crud quick-notes --no-pager
```

The workflow deliberately never opens app ports or transfers `.env` secrets.
Test a push or use **Run workflow** in the Actions tab.

## 10. Routine maintenance

Check services and Nginx:

```bash
sudo systemctl status nginx task-crud quick-notes --no-pager
sudo nginx -t
sudo certbot certificates
```

Check certificate renewal:

```bash
sudo systemctl status certbot.timer
sudo systemctl list-timers | grep certbot
```

Back up MongoDB separately and preserve the `.env` files. The VM's small
memory and disk are unsuitable for many concurrent services. Monitor capacity:

```bash
df -h
free -h
sudo journalctl -u task-crud -n 100 --no-pager
sudo journalctl -u quick-notes -n 100 --no-pager
```

For manual updates:

```bash
cd /opt/fastapi-project
git pull --ff-only
uv sync --package task-crud --package quick-notes --no-dev
sudo systemctl restart task-crud quick-notes
sudo systemctl status task-crud quick-notes --no-pager
```
