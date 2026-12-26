# 車両貸出管理システム（デモ）

車両を検索し、借りて、返すだけの小さなサーバーレスアプリです。Lambda（Python 3.15）、API Gateway、DynamoDB を [Powertools for AWS Lambda](https://docs.aws.amazon.com/powertools/python/latest/) と Terraform で組み立てています。

[AWS Emulator](https://docs.aws.amazon.com/emulator/latest/userguide/) にデプロイして、自分の PC の中だけで動かします。AWS アカウントは不要で、料金もかかりません。

## 動かす

必要なもの: Docker、[uv](https://docs.astral.sh/uv/)、Terraform 1.17 以降（1.x）、curl

```bash
tools/emulator.sh up     # エミュレーターを起動し、デプロイする
```

最後に表示される `url`（例: `http://127.0.0.1:9301`）をブラウザーで開いてください。

| コマンド | 内容 |
| --- | --- |
| `tools/emulator.sh up` | 起動とデプロイ。起動中なら変更だけを反映する |
| `tools/emulator.sh test` | デプロイしたアプリを HTTP でテストする |
| `tools/emulator.sh run <コマンド>` | 接続先をエミュレーターにしてコマンドを実行する（例: `run aws dynamodb list-tables`） |
| `tools/emulator.sh down` | 停止する。データもリソースもすべて消える |

エミュレーターの利用状況の送信（テレメトリー）は無効にしています。

## 構成

```mermaid
flowchart LR
    B[ブラウザー] --> G[API Gateway<br>HTTP API] --> A[Lambda<br>api] --> D[(DynamoDB)]
    S[EventBridge<br>Scheduler] -- 毎日4時 --> R[Lambda<br>reset] --> D
```

| 場所 | 役割 |
| --- | --- |
| `src/vehicle_rental/handlers/` | Lambda の入口 |
| `src/vehicle_rental/routes/` | HTTP の入出力と入力の検証 |
| `src/vehicle_rental/services/` | 貸出・返却のルール、初期データの投入 |
| `src/vehicle_rental/repositories/` | DynamoDB へのアクセスとキー設計 |
| `src/vehicle_rental/static/` | デモ画面 |
| `infra/` | Terraform |
| `tools/` | エミュレーターの起動とデプロイ |

## API

| メソッドとパス | 内容 |
| --- | --- |
| `GET /vehicles?name=&status=` | 車両の一覧・検索 |
| `GET /vehicles/{id}` | 車両の詳細 |
| `GET /vehicles/{id}/rentals` | 車両の貸出履歴 |
| `POST /vehicles/{id}/rent` | 借りる（貸出中なら 409） |
| `POST /vehicles/{id}/return` | 返す（貸出中でなければ 409） |
| `GET /members` | 会員の一覧 |
| `GET /members/{id}/rentals` | 会員の貸出履歴 |

詳しくは [docs/openapi.yaml](docs/openapi.yaml) を参照してください。車両と会員は固定の架空データです。

## 設計のポイント

- **二重貸出の防止**: 車両の状態と貸出履歴を、条件付きの DynamoDB トランザクションで同時に更新します。同時に借りようとしても、成功するのは1人だけです。
- **期限超過**: 保存せず、返却期限と日本時間の今日を比べて求めます。
- **エミュレーターの制約への対応**: AWS Emulator の Lambda は、コンパイル済みの拡張モジュールと AWS の公開レイヤーを使えません。そのため依存は純粋な Python のものに限り、zip に同梱しています。Pydantic を使う Powertools の機能と Tracer は使っていません。
- **誤操作の防止**: Terraform はエミュレーターのアカウント（`000000000000`）にしか適用できません。

認証がなく、エミュレーターも本番向けではないため、インターネットには公開しないでください。

## 開発

```bash
uv sync
uv run prek install          # コミット時の自動チェックを有効にする
uv run prek run --all-files  # 全ファイルをチェックする
uv run pytest --cov          # moto を使ったテスト（エミュレーター不要）
```

コミット時に ruff、ty、rumdl、`terraform fmt`、gitleaks を実行します。

## ライセンス

[MIT](LICENSE)
