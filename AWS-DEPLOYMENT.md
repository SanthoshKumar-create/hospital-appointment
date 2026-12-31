# Hospital Appointment — AWS EC2 DevOps upgrade

**Santhosh Kumar | GitHub + Jenkins + Docker + Docker Hub + Ansible + Kubernetes (K3s) + MySQL**

This guide uses ONE fresh EC2 t3.large Ubuntu 24.04 LTS x86_64 instance. Jenkins,
Docker, Ansible, Kubernetes and the application run on EC2. Your laptop only
downloads/transfers files, connects over SSH and opens a browser.

Your existing application source is cloned from:
https://github.com/SanthoshKumar-create/hospital-appointment.git

The upgrade is additive: the original Dockerfiles, frontend, backend, database
schema, Jenkinsfile and docker-compose.yml are unchanged. The AWS-specific
pipeline is Jenkinsfile.aws. Use a separate aws-k3s branch and Jenkins job.

## 1. Architecture

```text
GitHub (aws-k3s branch)
        |
   AWS EC2 t3.large
        |
   Jenkins ---- Ansible: verify server
        |
   Docker: build two images + disposable Compose integration test
        |
   Docker Hub: push versioned images
        |
   K3s: pull images using its own containerd runtime
        |
   Frontend Service (NodePort 30080)
        |
   Nginx Deployment (2 replicas, port 80)
        |
   Backend Service (ClusterIP, port 5000)
        |
   Flask Deployment (2 replicas)
        |
   Database Service (ClusterIP, port 3306)
        |
   MySQL StatefulSet (1 replica; 5 GiB PVC)
```

K3s uses its own containerd runtime; Docker builds and pushes images but does
not run the production Kubernetes pods. Compose runs only the isolated CI test.
The CI database is deleted when tests complete; the Kubernetes database persists.

## 2. Launch EC2 in AWS console

AWS Console > EC2 > Launch instances.

| Setting | Value |
|---|---|
| Name | hospital-devops-server |
| AMI | Ubuntu Server 24.04 LTS, 64-bit x86 |
| Instance type | t3.large (2 vCPU, 8 GiB RAM) |
| Storage | 40 GiB gp3, encrypted (50 GiB if you expect many builds) |
| Key pair | Create/select an RSA or ED25519 SSH key you control |
| Network | Public subnet, auto-assign public IPv4, internet outbound |
| Security group | Inbound SSH TCP 22 from My IP; TCP 30080 from My IP if accessing app directly |
| Jenkins access | SSH tunnel; no inbound 8080 necessary |

Do NOT open 3306, 5000, 6443, 18080 or 8080 to the Internet. Outbound connectivity
is needed for GitHub, package repositories, Docker Hub and K3s downloads.
For a demo, restrict the website to your own IP and use synthetic data. The
original app has unauthenticated read/create/delete endpoints and HTTP, not a
production security design.

t3.large is a paid instance. Storage, public IPv4 and possibly T3 surplus CPU
credits also cost money. Check your AWS pricing and credit eligibility. Stop
the instance after practice; storage charges can continue. Do not terminate it
if you need its data. One EC2 is not high availability.

## 3. Connect to EC2

The following two commands run in your LAPTOP terminal, not EC2. Replace
`YOUR_KEY.pem` and `EC2_PUBLIC_IP` with your actual values.

```bash
chmod 400 ~/Downloads/YOUR_KEY.pem
ssh -i ~/Downloads/YOUR_KEY.pem ubuntu@EC2_PUBLIC_IP
```

On EC2 check the machine:

```bash
whoami
cat /etc/os-release
free -h
df -h /
nproc
```

Expected: ubuntu, Ubuntu 24.04, approximately 8 GiB RAM, 2 vCPU.

## 4. Clone your working repository and add the AWS files

On EC2:

```bash
sudo apt update
sudo apt install -y git unzip ansible
git clone https://github.com/SanthoshKumar-create/hospital-appointment.git
cd ~/hospital-appointment
git switch -c aws-k3s
```

Download Hospital_AWS_DevOps_Upgrade.zip from this chat to your laptop.
Transfer it to EC2 using a SECOND laptop terminal (change the path if needed):

```bash
scp -i ~/Downloads/YOUR_KEY.pem ~/Downloads/Hospital_AWS_DevOps_Upgrade.zip ubuntu@EC2_PUBLIC_IP:~/
```

Back in the EC2 terminal:

```bash
cd ~/hospital-appointment
unzip -n ~/Hospital_AWS_DevOps_Upgrade.zip
chmod +x ci/*.sh
ls -la
find ansible kubernetes ci -type f | sort
git status
```

The archive is an overlay, not a replacement for your repository. You should
see this structure after extraction:

```text
hospital-appointment/
├── frontend/                  # existing source, Dockerfile, nginx.conf
├── backend/                   # existing app.py, requirements, Dockerfile
├── database/init.sql          # existing schema
├── .gitignore                 # existing
├── docker-compose.yml         # original working setup
├── Jenkinsfile                # original working pipeline
├── Jenkinsfile.aws            # NEW: AWS pipeline
├── AWS-DEPLOYMENT.md          # NEW: guide
├── ansible/
│   ├── inventory.ini
│   ├── setup-server.yml
│   └── verify-ci.yml
├── ci/
│   ├── compose.test.yml
│   ├── test.sh
│   ├── deploy.sh
│   └── health.sh
└── kubernetes/
    ├── namespace.yaml
    ├── mysql-service.yaml
    ├── mysql-statefulset.yaml
    ├── backend-service.yaml
    ├── backend-deployment.yaml
    ├── frontend-service.yaml
    └── frontend-deployment.yaml
```

No changes are needed to the actual Flask code or Nginx config, because the
Kubernetes services retain the original names (backend and database).

## 5. Run Ansible to install all tools

Run on EC2 as ubuntu. The playbook escalates the setup tasks with sudo.
It is intended for a *fresh* Ubuntu 24.04 instance; don't run it on an existing
production Docker/K3s server because it owns the K3s config.

```bash
cd ~/hospital-appointment
ansible --version
ansible -i ansible/inventory.ini hospital -m ping
ansible-playbook -i ansible/inventory.ini ansible/setup-server.yml --syntax-check
ansible-playbook -i ansible/inventory.ini ansible/setup-server.yml
```

The playbook installs Java 21, Git, Docker Engine, Buildx, Docker Compose and
Jenkins from official package repositories. It installs K3s using its official
stable-channel installer, disables the unnecessary Traefik and ServiceLB
components, enables Kubernetes Secret encryption at rest, and gives the
Jenkins user access to Docker and a private K3s kubeconfig.

Check:

```bash
java -version
sudo systemctl is-active docker jenkins k3s
sudo -u jenkins docker ps
sudo -u jenkins docker compose version
sudo -u jenkins env KUBECONFIG=/var/lib/jenkins/.kube/config kubectl get nodes
sudo kubectl get pods -A
sudo kubectl get storageclass
```

Expected node: Ready. StorageClass: local-path. Jenkins/docker/k3s: active.
The playbook grants Jenkins Docker group access and cluster-admin access
through a mode-0600 kubeconfig. Both are powerful privileged access (Docker
membership is effectively host-root access). Only use this design on a
dedicated learning instance with trusted source code and administrators.
Never run untrusted pull requests or share the kubeconfig.

## 6. Push added code to your GitHub branch

On EC2:

```bash
cd ~/hospital-appointment
git config user.name "Santhosh Kumar"
git config user.email "YOUR_GITHUB_EMAIL"
git add Jenkinsfile.aws ansible ci kubernetes AWS-DEPLOYMENT.md
git diff --cached --stat
git commit -m "Add AWS Ansible and K3s CI/CD deployment"
git push -u origin aws-k3s
```

If Git prompts for credentials, use your GitHub username and a current access
token authorized to write this repository (e.g. fine-grained token with Contents
read/write for this repo). GitHub account passwords are not accepted for Git
push over HTTPS. Do not put the token in a URL, Git command or committed file.
Use the password prompt. Your original main branch stays intact. Confirm the
aws-k3s branch exists on GitHub before configuring Jenkins.

## 7. Prepare Docker Hub

Sign in at https://hub.docker.com/ and create these two public repositories:

- santhoshkumar262005/hospital-frontend
- santhoshkumar262005/hospital-backend

The pipeline assumes those image names and public repositories. K3s can pull
them without a separate registry secret. If your Docker Hub username differs,
change REGISTRY in Jenkinsfile.aws before pushing. If the repositories must be
private, configure a Kubernetes imagePullSecret first; the supplied manifests
do not include private registry authentication.

Create a Docker Hub personal access token with read/write repository permissions
for push. Do not share it or commit it. Public images must contain application
code only, not credentials, real appointments or environment files.

## 8. Open Jenkins securely

In a SECOND laptop terminal, start a tunnel:

```bash
ssh -i ~/Downloads/YOUR_KEY.pem -N -L 18081:127.0.0.1:8080 ubuntu@EC2_PUBLIC_IP
```

Keep the command running. Open http://localhost:18081 in your laptop browser.
That webpage runs on remote EC2 Jenkins, not your local Jenkins. Port 18081
avoids conflict with your existing local port 8080.

On EC2 obtain the Jenkins one-time setup password:

```bash
sudo cat /var/lib/jenkins/secrets/initialAdminPassword
```

Paste into your browser only. Install suggested plugins; create an admin account.
Verify Pipeline, Git, Credentials Binding and Timestamper plugins are installed.
No Docker Pipeline, Kubernetes or Ansible plugins are required: the pipeline
runs their CLI tools. Configure Manage Jenkins > System > # of executors = 1
(on the built-in node, or via Nodes > Built-In Node > Configure). This job is a
trusted single-server lab. One executor reduces simultaneous RAM/CPU pressure.

## 9. Create Jenkins credentials (exact IDs)

Generate two NEW random MySQL passwords on EC2:

```bash
openssl rand -hex 24
openssl rand -hex 24
```

Remember which is root and which is the application user. Store them securely.
Do not reuse the old demo passwords; this is a new database.

Jenkins > Manage Jenkins > Credentials > System > Global credentials >
Add Credentials. Enter these exact IDs:

| Kind | ID | Secret/username and password |
|---|---|---|
| Username with password | dockerhub-creds | Username: santhoshkumar262005; password: Docker Hub access token |
| Secret text | hospital-root-password | First generated MySQL root password |
| Secret text | hospital-db-password | Second generated hospitaluser password |

Scope: Global. A Git credential is not needed for the public repository checkout.
The Jenkins pipeline injects DB secrets at deployment time. Kubernetes stores
them in a Secret named hospital-db, and uses the same password for both the
MySQL hospitaluser account and Flask DB_PASSWORD.

Important: MySQL initializes passwords only when its persistent volume is new.
Do not change Jenkins database credentials after the first deploy without
safely changing the actual DB accounts too. The deploy script rejects an
existing secret/password mismatch instead of resetting the database.

## 10. Create the Jenkins pipeline job

1. Dashboard > New Item.
2. Name: hospital-aws-k3s.
3. Select Pipeline > OK.
4. Pipeline > Definition: Pipeline script from SCM.
5. SCM: Git.
6. Repository URL: https://github.com/SanthoshKumar-create/hospital-appointment.git
7. Branch Specifier: */aws-k3s
8. Script Path: Jenkinsfile.aws (NOT Jenkinsfile).
9. Save, then Build Now. Open Console Output.

For automatic CI/CD on pushes during the lab, configure Build Triggers >
Poll SCM with `H/5 * * * *`. This polls every five minutes and needs no public
Jenkins webhook endpoint. It is optional; manually triggering builds works too.

Expected stages:
1. Git Checkout — checkout branch and generate versioned image tag.
2. Ansible Server Verification — checks Docker, Compose, Kubernetes, storage.
3. Docker Build — builds original Flask and Nginx Dockerfiles.
4. Docker Integration Test — temporary MySQL + backend + frontend on 127.0.0.1:18080, GET health and appointments endpoints, removes CI containers/volume.
5. Docker Hub Push — logs in with Jenkins credentials; pushes both versioned images.
6. Kubernetes Deploy — namespace, Secret, ConfigMap, MySQL, backend, frontend, waits for rollouts.
7. Health Check — verifies frontend, backend and appointments API via NodePort.

Expected if every stage succeeds:

```text
Hospital Application Successfully Deployed on AWS K3s!
Finished: SUCCESS
```

The first build may take several minutes downloading dependencies and images.
The pipeline has a 35-minute timeout and sequential deployment.

## 11. Verify Kubernetes on EC2

```bash
sudo kubectl get nodes -o wide
sudo kubectl -n hospital get pods -o wide
sudo kubectl -n hospital get deploy,statefulset
sudo kubectl -n hospital get svc
sudo kubectl -n hospital get pvc
```

Expected (pod suffixes differ):

```text
database-0                  1/1 Running
backend-<replica-1>          1/1 Running
backend-<replica-2>          1/1 Running
frontend-<replica-1>         1/1 Running
frontend-<replica-2>         1/1 Running
```

Services: frontend NodePort 80:30080/TCP; backend ClusterIP 5000;
database ClusterIP 3306. database-headless is for StatefulSet identity.
Persistent volume claim data-database-0: Bound (5 GiB requested).

Note: K3s local-path uses disk on this EC2 instance; the PVC is not an independent
or highly available AWS EBS volume. It survives pod replacement, not necessarily
instance termination or disk loss. Back up important data separately.

## 12. Open frontend and check backend

If TCP 30080 is allowed from your IP, open:
- http://EC2_PUBLIC_IP:30080/
- http://EC2_PUBLIC_IP:30080/api/health
- http://EC2_PUBLIC_IP:30080/api/appointments

Alternatively keep 30080 closed and forward through SSH to the node's private
IP. On EC2 get it:

```bash
sudo kubectl get nodes -o wide
```

In a laptop terminal (replace EC2_PRIVATE_IP and EC2_PUBLIC_IP):

```bash
ssh -i ~/Downloads/YOUR_KEY.pem -N -L 18082:EC2_PRIVATE_IP:30080 ubuntu@EC2_PUBLIC_IP
```

Browse http://localhost:18082 instead. The health endpoint should return
`{"status":"healthy"}`. The appointments API returns an array; initial DB may be empty.

From EC2 test using its node private IP automatically:

```bash
NODE_IP="$(sudo kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')"
curl -fsS "http://$NODE_IP:30080/api/health"
curl -fsS "http://$NODE_IP:30080/api/appointments"
```

Backend logs:

```bash
sudo kubectl -n hospital logs -l app=backend --all-containers=true --tail=60
sudo kubectl -n hospital logs -l app=frontend --tail=60
```

## 13. Test database end to end

Open the UI, book one **synthetic** appointment with a made-up name, phone,
doctor and a valid future date/time. Then log into MySQL using the app account:

```bash
sudo kubectl -n hospital exec -it database-0 -- mysql -u hospitaluser -p hospital
```

Type the actual secret text stored under hospital-db-password (not the ID).
It won't appear as you type. At mysql prompt:

```sql
SHOW TABLES;
DESCRIBE appointments;
SELECT id, name, doctor, appointment_date, appointment_time
FROM appointments ORDER BY id DESC LIMIT 10;
EXIT;
```

The newly booked record should appear. You can also cancel the synthetic
appointment from the UI and confirm it disappears.

The new AWS database starts empty; local laptop Docker data will not migrate
automatically. If migration is needed, export and import a verified SQL backup
as a separate task.

## 14. Kubernetes practical exercises

Scale backend (temporarily; next Jenkins deployment restores replica count to 2):

```bash
sudo kubectl -n hospital scale deployment/backend --replicas=3
sudo kubectl -n hospital get pods -l app=backend
sudo kubectl -n hospital scale deployment/backend --replicas=2
```

Self-healing: delete one frontend pod (do not delete the MySQL PVC):

```bash
POD="$(sudo kubectl -n hospital get pod -l app=frontend -o jsonpath='{.items[0].metadata.name}')"
sudo kubectl -n hospital delete pod "$POD"
sudo kubectl -n hospital get pods -l app=frontend -w
```

Kubernetes creates a replacement. Ctrl+C to exit watch.

Rolling update: change your own frontend index.html in the aws-k3s branch;
commit/push, build again, then view:

```bash
sudo kubectl -n hospital rollout history deployment/frontend
sudo kubectl -n hospital rollout status deployment/frontend
```

A rollback reverses the selected Deployment image revision; rollback frontend
and backend together if a release changes both. This does not revert DB changes.
The next Jenkins build deploys the checked-out branch again.

```bash
sudo kubectl -n hospital rollout undo deployment/frontend
sudo kubectl -n hospital rollout undo deployment/backend
```

## 15. Troubleshooting

| Symptom | Command / action |
|---|---|
| Jenkins not running | sudo systemctl status jenkins; sudo journalctl -u jenkins -n 80 --no-pager |
| Docker permission denied | sudo -u jenkins docker ps; if wrong, rerun setup, or sudo usermod -aG docker jenkins followed by sudo systemctl restart jenkins |
| Missing credential ID | Create exact ID from section 9; use correct credential kind |
| Kubeconfig permission or expired certificate | sudo -u jenkins env KUBECONFIG=/var/lib/jenkins/.kube/config kubectl get nodes; rerun Ansible setup to refresh private kubeconfig |
| Port collision in CI (18080) | sudo ss -lntp (look for :18080); check existing test job/container, don't stop unrelated services |
| ImagePullBackOff | Check pod describe; confirm pushed tag and public Docker Hub repo / rate limits |
| CrashLoopBackOff | sudo kubectl -n hospital logs POD_NAME --previous |
| DB access denied / health failed | Verify original secret and persisted DB accounts; never delete PVC just to reset password |
| PVC Pending | sudo kubectl get storageclass; sudo kubectl -n hospital describe pvc data-database-0; local-path uses WaitForFirstConsumer |
| Container not Ready | sudo kubectl -n hospital describe pod POD_NAME; sudo kubectl -n hospital get events --sort-by=.lastTimestamp |
| Website not accessible | Check security group, public IP, node/service/pod status and API health from EC2 |
| Build slow / SSH freezes | free -h; df -h; top; sudo docker system df; sudo journalctl -k -n 100 --no-pager; check AWS CPU credits |
| Disk filling up | inspect Docker and K3s separately; remove only explicitly identified old unused images after verification; never run volume prune blindly |

```bash
sudo systemctl status k3s
sudo kubectl -n hospital get events --sort-by=.lastTimestamp
sudo kubectl -n hospital logs database-0 --tail=100
sudo kubectl -n hospital describe pod database-0
free -h
df -h /
sudo docker system df
sudo docker stats --no-stream
```

Docker stats shows Docker containers, not K3s pods. K3s includes metrics-server
by default; after it is ready, use `sudo kubectl top nodes` and
`sudo kubectl -n hospital top pods`. During CI, Docker and K3s share the same
EC2 RAM, CPU and disk; no guarantee of a particular memory consumption.

Do not delete the namespace or PVC to stop the instance, as that risks losing
data. Stop from AWS console; start again later. EC2 public IP may change.
Jenkins, Docker and K3s are enabled at boot. Verify status after restart.

## 16. What was verified and what remains

The repository's compose file, Flask configuration/routes, and Nginx
proxy configuration were inspected. The added Kubernetes files reuse the same
service names and environment variables. The original source remains in GitHub.

The supplied code was checked for YAML parsing and Bash syntax. This is a
prepared upgrade, not a deployed AWS instance: real Jenkins/Ansible execution,
Docker builds, and Kubernetes live validation must be performed on your EC2.
A fresh test database is created; this is not a production-grade HA or
authenticated medical application.

Official references:
- https://www.jenkins.io/doc/book/installing/linux/
- https://docs.docker.com/engine/install/ubuntu/
- https://docs.k3s.io/quick-start
- https://docs.k3s.io/installation/configuration
- https://docs.k3s.io/cluster-access
- https://docs.k3s.io/security/secrets-encryption

For each new file's complete contents, see the companion
Hospital_AWS_DevOps_Full_Guide.md or open the file directly in the ZIP.
