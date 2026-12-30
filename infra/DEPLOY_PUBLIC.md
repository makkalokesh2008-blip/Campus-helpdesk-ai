# Public Cloud Deployment Guide (AWS EC2 Ubuntu + Docker Compose)

> **Security & Billing Warning**: Never commit `.env` or `infra/.env` to Git. Terminate temporary demo EC2 instances and unattached EBS volumes immediately after grading so no recurring cloud charges accrue.

---

## 1. Provision EC2 Instance
1. Launch an **Ubuntu 24.04 LTS** EC2 instance (`t3.medium` or `t3.large` with 30 GB GP3 root volume).
2. Configure Security Group Inbound Rules:
   - `SSH (22)`: **My IP** only
   - `HTTP (80)`: `0.0.0.0/0`
   - `HTTPS (443)`: `0.0.0.0/0` (if attaching TLS via Caddy/Certbot)
   - Keep ports `8000`–`8004` **closed** publicly (`gateway` Nginx is the sole public entry point).
3. In **MongoDB Atlas -> Network Access**, allow the EC2 instance public IP (or temporary `0.0.0.0/0` solely during grading).

## 2. Install Docker & Clone Repository
```bash
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git
sudo usermod -aG docker $USER
newgrp docker

git clone https://github.com/makkalokesh2008-blip/Campus-helpdesk-ai.git
cd Campus-helpdesk-ai
```

## 3. Securely Copy Local Secrets (`scp` — never paste keys into Git!)
From your local Windows PowerShell:
```powershell
scp -i <your-key.pem> .env ubuntu@<EC2_PUBLIC_IP>:~/Campus-helpdesk-ai/.env
scp -i <your-key.pem> infra/.env ubuntu@<EC2_PUBLIC_IP>:~/Campus-helpdesk-ai/infra/.env
```

Update `CORS_ORIGINS` in `.env` and `infra/.env` on EC2 to include `http://<EC2_PUBLIC_IP>` (and `https://<domain>` if applicable), and set `VITE_SHOW_DEMO_HINTS=false`.

## 4. Build & Launch Microservices
```bash
docker compose -f infra/docker-compose.yml up -d --build
docker compose -f infra/docker-compose.yml ps
```

Verify health from inside EC2:
```bash
curl -s http://127.0.0.1/nginx-health
curl -s http://127.0.0.1/api/health
```

Visit `http://<EC2_PUBLIC_IP>` in your browser to inspect all 4 portals (Student, Warden, Operator, Admin).

## 5. Mandatory Post-Demo Cleanup Checklist
```bash
# Stop containers & remove volumes on EC2 before termination
docker compose -f infra/docker-compose.yml down -v
```
- [ ] Terminate the EC2 instance in AWS Console
- [ ] Verify EBS volumes & Elastic IPs are deleted
- [ ] Remove temporary `0.0.0.0/0` IP whitelist entry in MongoDB Atlas Network Access
