# 車両貸出管理システム（デモ）

車両を検索し、借りて、返すだけの小さなサーバーレスアプリです。AWS Lambda（Python 3.15）、API Gateway、DynamoDB で動き、[Powertools for AWS Lambda](https://docs.aws.amazon.com/powertools/python/latest/) と Terraform を使っています。

認証はありません。車両と会員は固定の架空データで、毎日4時（日本時間）に初期状態へ戻ります。

## 構成

```mermaid
flowchart LR
    B[ブラウザ] --> G[API Gateway<br>HTTP API] --> A[Lambda<br>api] --> D[(DynamoDB)]
    S[EventBridge<br>Scheduler] -- 毎日4時 --> R[Lambda<br>reset] --> D
```

| 場所 | 役割 |
| --- | --- |
| `src/vehicle_rental/handlers/` | Lambda の入口 |
| `src/vehicle_rental/routes/` | HTTP の入出力 |
| `src/vehicle_rental/services/` | 貸出・返却のルール、初期データの投入 |
| `src/vehicle_rental/repositories/` | DynamoDB へのアクセスとキー設計 |
| `src/vehicle_rental/static/` | デモ画面 |
| `infra/` | Terraform |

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

詳しい仕様はコードから生成され、`/docs`（Swagger UI）で確認できます。

## 設計のポイント

- **二重貸出の防止**: 車両の状態と貸出履歴を、条件付きの DynamoDB トランザクションで同時に更新します。同時に借りようとしても、成功するのは1人だけです。
- **期限超過**: 保存せず、返却期限と日本時間の今日を比べて求めます。
- **公開への備え**: 自由入力を保存する API は置かず、API Gateway で流量を制限しています。

## ローカルで試す

[uv](https://docs.astral.sh/uv/) が必要です。AWS アカウントは要りません。

```bash
uv sync
uv run python -m tools.local_server   # http://127.0.0.1:8000
```

## 開発

```bash
uv run prek install          # コミット時の自動チェックを有効にする
uv run prek run --all-files  # 全ファイルをチェックする
uv run pytest --cov
```

コミット時に ruff、ty、rumdl、`terraform fmt`、gitleaks を実行します。

## デプロイ

Terraform 1.17 以降（1.x）と AWS の認証情報が必要です。

```bash
cd infra
cp terraform.tfvars.example terraform.tfvars   # 任意: 予算アラートの送信先を設定
terraform init
terraform plan
terraform apply                                # 初期データも投入される
```

デモ画面の URL は `terraform output url` で表示できます。削除は `terraform destroy` です。

state は `infra/terraform.tfstate` に保存され、コミットされません。このファイルを失うと Terraform から削除できなくなるので注意してください。

## ライセンス

[MIT](LICENSE)
