#!/usr/bin/env bash
# AWS Emulator の起動、デプロイ、停止。使い方は README を参照。
set -euo pipefail
cd "$(dirname "$0")/.."

NAME=vehicle-rental-emulator
PORT=9297
API_PORTS=9300-9309 # HTTP API ごとに1つずつ割り当てられる
FILES="$HOME/.aws/emulator/$PORT"

# この後のコマンドが本物の AWS へ接続しないように、接続先と認証情報を差し替える
use_emulator() {
  unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_PROFILE AWS_DEFAULT_PROFILE \
    AWS_WEB_IDENTITY_TOKEN_FILE AWS_ROLE_ARN AWS_ROLE_SESSION_NAME \
    AWS_CONTAINER_CREDENTIALS_RELATIVE_URI AWS_CONTAINER_CREDENTIALS_FULL_URI \
    AWS_CONTAINER_AUTHORIZATION_TOKEN
  export AWS_ENDPOINT_URL="https://127.0.0.1:$PORT"
  export AWS_SHARED_CREDENTIALS_FILE="$FILES/emulator_credentials"
  export AWS_CONFIG_FILE="$FILES/config"
  export AWS_CA_BUNDLE="$FILES/ca.pem"
  export AWS_EC2_METADATA_DISABLED=true
  export AWS_REGION=ap-northeast-1 AWS_DEFAULT_REGION=ap-northeast-1
  export AWS_PAGER=""
}

is_running() {
  [ -n "$(docker ps -q --filter "name=^$NAME\$")" ]
}

start() {
  docker build -q -t "$NAME" tools/emulator >/dev/null
  mkdir -p "$FILES" # 先に作らないと root の所有になる
  docker run -d --rm --name "$NAME" \
    --cap-drop ALL --security-opt no-new-privileges --read-only \
    --memory=2g --memory-swap=2g --user "$(id -u):$(id -g)" \
    -e EMULATOR_TELEMETRY=off -e "EMULATOR_LISTENER_PORT_RANGE=$API_PORTS" \
    -p "127.0.0.1:$PORT:$PORT" -p "127.0.0.1:$API_PORTS:$API_PORTS" \
    -v "$FILES:/home/emulator/.aws/emulator/$PORT" \
    "$NAME" >/dev/null
  for _ in $(seq 60); do
    curl -sf --cacert "$FILES/ca.pem" "https://127.0.0.1:$PORT/__admin/health" >/dev/null && return
    sleep 0.5
  done
  echo "エミュレーターが起動しませんでした" >&2
  docker logs "$NAME" >&2 || true
  exit 1
}

build_package() {
  rm -rf build/lambda
  mkdir -p build/lambda
  uv export --frozen --quiet --no-default-groups --no-emit-project --output-file build/requirements.txt
  uv pip install --quiet --python 3.15 --only-binary :all: --require-hashes \
    --target build/lambda --requirements build/requirements.txt
  if find build/lambda -name '*.so' | grep .; then
    echo "コンパイル済みの拡張モジュールは AWS Emulator で動きません" >&2
    exit 1
  fi
  rm -rf build/lambda/bin
  cp -r src/vehicle_rental build/lambda/
}

discard_state() {
  # エミュレーターを止めるとリソースも消えるため、state だけ残ると食い違う
  rm -f infra/terraform.tfstate infra/terraform.tfstate.backup
}

case "${1:-}" in
  up)
    if ! is_running; then
      discard_state
      start
    fi
    use_emulator
    build_package
    terraform -chdir=infra init -input=false >/dev/null
    terraform -chdir=infra apply -input=false -auto-approve
    ;;
  test)
    use_emulator
    DEMO_URL="$(terraform -chdir=infra output -raw url)"
    RESET_FUNCTION="$(terraform -chdir=infra output -raw reset_function)"
    export DEMO_URL RESET_FUNCTION
    uv run pytest tests/e2e "${@:2}"
    ;;
  run)
    use_emulator
    "${@:2}"
    ;;
  down)
    if is_running; then docker stop "$NAME" >/dev/null; fi
    discard_state
    ;;
  *)
    echo "使い方: $0 up | test | run <コマンド> | down" >&2
    exit 2
    ;;
esac
