# aws-lambda-dynamo-vehicle

## 車両貸出管理システム

## TODO

- `api.yaml`に基づき実装, `api.tf`化
- dynamoトランザクション
- `moto`でpytest

## init

```bash
poetry env use ~/.pyenv/versions/3.11.6/bin/python3.11
pants tailor ::
```

## build&deploy

- 案1. pantsでlambda build->zipをterraform下へ移動->CLI apply  

    ```bash
    pants package src/vehicles/:lambda
    unzip -l dist/lambda_vehicles.zip
    mv dist/lambda_vehicles.zip ./terraform/
    cd terraform && terraform plan  && terraform apply -auto-approve
    ```

    出力先が, `dist/`関数名が`handler`にrenameされるなどの制限がある.
- 案2. VSC連携でplan&apply  
    試しにdeployなどできないが, ある程度固まったらそれでいい.
