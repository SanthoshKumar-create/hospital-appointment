# Hospital Appointment Booking System

A three-tier demo application deployed on a single AWS EC2 instance using GitHub, Jenkins, Docker, Docker Compose, and Ansible.

## Architecture

```text
GitHub -> Jenkins CI/CD -> Docker image build -> Ansible playbook
                                                    |
                                                 Docker Compose
                                                    |
                           Nginx frontend -> Flask + Gunicorn -> MySQL 8.4
                                :80               :5000           :3306
                                                                  |
                                                    hospital_hospital-data
```

Amazon Linux 2023, one EC2 instance, and the existing Jenkins job are assumed. The two Jenkins pipeline files are identical by design: use either one as the Script Path, not two jobs managing the same Compose project. This edition does not deploy Kubernetes or Terraform and does not require Docker Hub.

## 1. Project files

```text
hospital-appointment/
├── frontend/
│   ├── Dockerfile
│   ├── index.html
│   └── nginx.conf
├── backend/
│   ├── Dockerfile
│   ├── app.py
│   └── requirements.txt
├── database/
│   └── init.sql
├── ansible/
│   ├── inventory.ini
│   └── deploy.yml
├── docker-compose.yml
├── Jenkinsfile
├── Jenkinsfile.aws
├── README.md
└── .gitignore
```

## 2. Before updating the existing EC2 deployment

Keep the existing working containers, database credentials and named volume. The Compose project is named `hospital`; the MySQL volume is `hospital_hospital-data`. Confirm that these are the names in your current deployment before updating.

```bash
sudo docker ps
sudo docker volume ls
curl -fsS http://127.0.0.1/api/health
```

Back up your database before a deployment. Do not delete the MySQL volume or change the existing MySQL credential values just to test this upgrade. Ansible does not run a database reset or migration. MySQL initialization environment variables and init.sql are used when initializing an empty data directory, not to reset existing passwords.

Install Ansible on the same Amazon Linux 2023 EC2 instance:

```bash
sudo dnf install -y ansible-core
ansible --version
ansible-playbook --version
```

Check that Jenkins can use the existing Docker and Ansible installations:

```bash
sudo -u jenkins -H docker ps
sudo -u jenkins -H docker compose version
sudo -u jenkins -H docker buildx version
sudo -u jenkins -H ansible-playbook --version
sudo -u jenkins -H ansible localhost -c local -m ping
```

If Docker socket access fails, and this is your trusted dedicated Jenkins instance:

```bash
sudo usermod -aG docker jenkins
sudo systemctl restart jenkins
sudo -u jenkins -H docker ps
```

Docker group membership gives root-equivalent access to the host. Do not give it to untrusted users or allow untrusted Jenkins jobs. No passwordless sudo for Jenkins is required by this playbook. The Docker Engine, Compose v2 and a compatible Buildx version must already be installed, as in the working deployment.

## 3. GitHub

Extract this ZIP and copy the contents of its `hospital-appointment` folder into your existing local Git checkout. Keep the existing `.git` directory. Do not upload the ZIP itself as a replacement for the source files.

Repository: https://github.com/SanthoshKumar-create/hospital-appointment

From your existing repository root:

```bash
git status
git add frontend backend database ansible docker-compose.yml Jenkinsfile Jenkinsfile.aws README.md .gitignore
git commit -m "Add Ansible to hospital deployment pipeline"
git push origin main
```

Review `git diff --cached` before committing. Never commit a database password, .env, token, private key or Jenkins secret. Do not force-push.

## 4. Jenkins credentials

Use the existing Jenkins credentials (Manage Jenkins > Credentials > System > Global credentials):

| ID | Kind | Secret value |
| --- | --- | --- |
| hospital-root-password | Secret text | Existing MySQL root password |
| hospital-db-password | Secret text | Existing hospitaluser password |

The database name is `hospital`, with application username `hospitaluser`. These IDs are not the passwords. No new credentials are required for Ansible because it uses a local connection on this instance. Jenkins binds the secrets into the Compose environment only in stages that require them.

## 5. Jenkins pipeline configuration

Use your existing `server` Pipeline job. In Configure, select Pipeline script from SCM, Git, repository URL from step 3, branch `*/main` and Script Path `Jenkinsfile` (or `Jenkinsfile.aws` if that is the name already used). Save and click Build Now.

Expected stage sequence:

1. Git Checkout
2. Preflight (Docker, Buildx, Ansible syntax and local connection)
3. Validate Docker Compose
4. Build Docker Images
5. Deploy Using Ansible
6. Health Check
7. Verify Containers

Ansible runs as the Jenkins user. It validates configuration, starts the three Compose services, restarts Nginx to refresh the backend address, retries the health endpoint and prints container status. It uses the same Docker daemon and the same project as before. A short frontend interruption may occur when restarting or updating containers.

## 6. Verify

```bash
sudo docker ps
curl -fsS http://127.0.0.1/api/health
sudo docker volume inspect hospital_hospital-data
```

Expected: frontend and backend running; database running and healthy; API health response `{"status":"healthy"}`. Open `http://<EC2-public-IP>` from an allowed client. Create a synthetic appointment and confirm that it appears in the UI.

To check MySQL interactively, use the existing password stored under hospital-db-password (input is not echoed):

```bash
sudo docker exec -it hospital-database-1 mysql -u hospitaluser -p hospital
```

```sql
SHOW TABLES;
SELECT COUNT(*) FROM appointments;
EXIT;
```

If access is denied, check the stored password and database account rather than removing the MySQL volume.

## 7. Ports and safe testing

| Component | Port | Network scope |
| --- | --- | --- |
| SSH | 22 | Restrict to your trusted IP |
| Nginx frontend | 80 | Restrict to your trusted test IP |
| Jenkins | 8080 | Restrict to trusted admin access |
| Flask/Gunicorn | 5000 | Internal Docker network |
| MySQL | 3306 | Internal Docker network |

This is an educational demo, not a production hospital application. It has no user authentication, authorization or HTTPS configuration; the appointment API can list and cancel records. Use only fictional test data and restrict access with the EC2 Security Group. Do not expose the demo or Jenkins to the open internet or store actual patient information. Production use requires security and privacy controls.

The earlier application code and database schema are preserved. Ansible automates deployment, not initial AWS infrastructure provisioning. The project name is explicitly set to hospital to retain the existing named volume. The archive has not been deployed to your live EC2 instance; run the Jenkins job to verify end-to-end.

## Troubleshooting

- `ansible-playbook: command not found`: install ansible-core and verify access as jenkins.
- `Missing credentials`: confirm the two exact Secret text credential IDs.
- `Permission denied ... docker.sock`: check the trusted Jenkins user's Docker group and restart the Jenkins service if its group membership changed.
- `compose build requires buildx ...`: verify Buildx as jenkins; use your previously working compatible version.
- Port 80 in use: inspect `sudo ss -tulpn | grep ':80 '`. Do not stop an unrelated production service.
- Backend/database error: check `sudo docker logs --tail 80 hospital-backend-1` and `sudo docker logs --tail 80 hospital-database-1`. Redact secrets and personal information before sharing logs.
- Health check failure: do not delete the database volume. Inspect the first failing stage.
