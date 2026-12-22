#!/usr/bin/env bash
set -euo pipefail

REPOSITORY_URL="REPLACE_WITH_GIT_REPOSITORY_URL"
REPOSITORY_REF="main"
APP_DIRECTORY="/opt/rag-app"
AWS_REGION="REPLACE_WITH_AWS_REGION"
GROQ_SECRET_ID="rag-app/groq-api-key"
DOCKER_COMPOSE_VERSION="v2.30.3"

dnf update -y
dnf install -y docker git curl
systemctl enable --now docker
usermod -aG docker ec2-user

install -d /usr/local/lib/docker/cli-plugins
curl --fail --location --show-error \
  "https://github.com/docker/compose/releases/download/${DOCKER_COMPOSE_VERSION}/docker-compose-linux-$(uname -m)" \
  --output /usr/local/lib/docker/cli-plugins/docker-compose
chmod 0755 /usr/local/lib/docker/cli-plugins/docker-compose
docker compose version

mkdir -p "${APP_DIRECTORY}"
git clone --branch "${REPOSITORY_REF}" "${REPOSITORY_URL}" "${APP_DIRECTORY}"
cd "${APP_DIRECTORY}"

GROQ_API_KEY="$(aws secretsmanager get-secret-value \
  --region "${AWS_REGION}" \
  --secret-id "${GROQ_SECRET_ID}" \
  --query SecretString \
  --output text)"

umask 077
cat > .env <<EOF
GROQ_API_KEY=${GROQ_API_KEY}
APP_ENV=production
LOG_LEVEL=INFO
RAG_BIND_ADDRESS=0.0.0.0
EOF

docker compose up --build --detach