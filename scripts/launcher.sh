#!/usr/bin/env bash
# Shared launcher for macOS and Linux, used by Start-Mac.command / Start-Linux.sh etc.
# Usage: scripts/launcher.sh start|stop
# Everything is automatic: .env with random secrets, free ports, build, health wait, browser.
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
ACTION="${1:-start}"
OS="$(uname -s)"
ENV_FILE="$ROOT/.env"
LOG_FILE="$ROOT/error-log.txt"
# Docker Desktop for Mac puts its CLI here; a fresh install may not be on PATH yet.
export PATH="$PATH:/usr/local/bin:/opt/homebrew/bin:/Applications/Docker.app/Contents/Resources/bin"

say()  { printf '%s\n' "$1"; if [ -n "${2:-}" ]; then printf '   %s\n' "$2"; fi; }
step() { echo; say "▶ $1" "${2:-}"; }
finish() {
  if [ -t 0 ]; then echo; read -r -p "Enterキーを押すと閉じます / Press Enter to close " _ || true; fi
  exit "$1"
}
fail() { echo; say "✖ $1" "${2:-}"; finish 1; }

# ---------------------------------------------------------------- .env helpers
get_env() { [ -f "$ENV_FILE" ] && grep -E "^$1=" "$ENV_FILE" | tail -n 1 | cut -d= -f2- | tr -d '\r'; }
set_env() {
  local tmp="$ENV_FILE.tmp"
  if grep -qE "^$1=" "$ENV_FILE"; then
    awk -v k="$1" -v v="$2" 'BEGIN{FS=OFS="="} $1==k{print k"="v; next} {print}' "$ENV_FILE" > "$tmp" && mv "$tmp" "$ENV_FILE"
  else
    printf '\n%s=%s\n' "$1" "$2" >> "$ENV_FILE"
  fi
}
secret() { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 40; }

# ---------------------------------------------------------------- port helpers
port_busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") >/dev/null 2>&1; }
free_port() {
  local p="$1"
  while [ "$p" -lt $(( $1 + 200 )) ]; do
    if ! port_busy "$p"; then echo "$p"; return 0; fi
    p=$(( p + 1 ))
  done
  return 1
}
stack_running() { [ -n "$(docker compose ps --status running -q "$1" 2>/dev/null)" ]; }

# ---------------------------------------------------------------- Docker checks
check_docker() {
  step "Docker を確認しています…" "Checking Docker..."
  if ! command -v docker >/dev/null 2>&1; then
    fail "Docker がインストールされていません。" \
         "Docker is not installed. 「Docker Desktop」をインストールしてから、もう一度起動してください: https://www.docker.com/products/docker-desktop/"
  fi

  if ! docker info >/dev/null 2>&1; then
    if [ "$OS" = "Linux" ] && docker info 2>&1 | grep -qi "permission denied"; then
      fail "Docker を使う権限がありません。" \
           "Run once in a terminal:  sudo usermod -aG docker \$USER  → その後ログアウト／再ログインしてください (log out and back in)."
    fi
    say "  Docker を起動しています（最大3分）…" "  Starting Docker (up to 3 minutes)..."
    if [ "$OS" = "Darwin" ]; then
      open -a Docker >/dev/null 2>&1 || true
    else
      systemctl --user start docker-desktop >/dev/null 2>&1 || true
    fi
    local waited=0
    until docker info >/dev/null 2>&1; do
      if [ "$waited" -ge 180 ]; then
        fail "Docker が起動していません。" \
             "Docker is not running. Docker Desktop を開いて、起動が完了してから（クジラのアイコン）もう一度お試しください。"
      fi
      sleep 3; waited=$(( waited + 3 )); printf '.'
    done
    echo
  fi

  if ! docker compose version >/dev/null 2>&1; then
    fail "Docker Compose が見つかりません。" \
         "Docker Compose v2 is missing. 最新の Docker Desktop をインストールしてください。"
  fi
}

# ---------------------------------------------------------------- settings
prepare_env() {
  local created=0
  if [ ! -f "$ENV_FILE" ]; then
    step "初回設定ファイル (.env) を作成しています…" "Creating the settings file (.env)..."
    cp "$ROOT/.env.example" "$ENV_FILE"
    created=1
  fi

  # Replace placeholder secrets with random ones. The DB password is only changed while no
  # database exists yet, because an existing database keeps its original password.
  case "$(get_env ADMIN_TOKEN)" in ""|change-this-admin-token|change-me) set_env ADMIN_TOKEN "$(secret)";; esac
  case "$(get_env POSTGRES_PASSWORD)" in
    ""|change-this-db-password)
      if [ "$created" = 1 ] || ! docker volume inspect jpdisc_pgdata >/dev/null 2>&1; then
        set_env POSTGRES_PASSWORD "$(secret)"
      fi;;
  esac

  # Ports: keep the saved ones; pick free ones if unset or taken by another program.
  local key default svc current new
  for spec in "FRONTEND_PORT 3000 frontend" "BACKEND_PORT 8000 backend"; do
    set -- $spec; key=$1; default=$2; svc=$3
    current="$(get_env "$key")"
    if [ -n "$current" ] && { stack_running "$svc" || ! port_busy "$current"; }; then continue; fi
    new="$(free_port "${current:-$default}")" || fail "空いているポートが見つかりません。" "No free port found."
    if [ -n "$current" ] && [ "$new" != "$current" ]; then
      say "  ポート $current は他のアプリが使用中のため $new を使います。" "  Port $current is in use by another app; using $new."
    fi
    set_env "$key" "$new"
  done
}

# ---------------------------------------------------------------- actions
start() {
  echo "=============================================="
  echo "  国内ECサイト探索システム を起動します"
  echo "  Starting Japanese EC Website Discovery"
  echo "=============================================="
  check_docker
  prepare_env
  local port url
  port="$(get_env FRONTEND_PORT)"; url="http://localhost:$port"

  step "アプリを準備しています。初回は10〜15分ほどかかります（2回目以降は数十秒）。" \
       "Building and starting. The first time takes 10-15 minutes; later starts take seconds."
  if ! docker compose up -d --build; then
    docker compose logs --no-color --tail 300 > "$LOG_FILE" 2>&1
    fail "起動に失敗しました。" "Start failed. 詳細を error-log.txt に保存しました。このファイルを担当者に送ってください (send error-log.txt to support)."
  fi

  step "起動完了を待っています…" "Waiting for the app to respond..."
  local waited=0
  until curl -fsS -o /dev/null "$url/api/health" 2>/dev/null; do
    if [ "$waited" -ge 300 ]; then
      docker compose logs --no-color --tail 300 > "$LOG_FILE" 2>&1
      fail "アプリが応答しません。" "The app does not respond. error-log.txt を担当者に送ってください (send error-log.txt to support)."
    fi
    sleep 3; waited=$(( waited + 3 )); printf '.'
  done
  echo

  if [ "$OS" = "Darwin" ]; then open "$url"; else (xdg-open "$url" >/dev/null 2>&1 &); fi

  echo
  echo "=============================================="
  say "✔ 起動しました！ ブラウザで次のアドレスを開いてください:" "Ready! Open this address in your browser:"
  echo
  echo "     $url"
  echo
  say "  ソース管理の管理者トークン / Admin token for ソース管理:" "$(get_env ADMIN_TOKEN)"
  echo
  say "  終了するときは「Stop」ファイルをダブルクリックしてください。" "To shut down, double-click the Stop file."
  echo "=============================================="
  finish 0
}

stop() {
  check_docker
  step "停止しています…" "Stopping..."
  if docker compose down; then
    say "✔ 停止しました。データは保存されています。" "Stopped. Your data is kept."
  else
    fail "停止できませんでした。" "Could not stop."
  fi
  finish 0
}

case "$ACTION" in
  start) start ;;
  stop)  stop ;;
  *) echo "usage: $0 start|stop"; exit 2 ;;
esac
