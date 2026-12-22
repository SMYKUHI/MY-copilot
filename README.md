# MY-copilot

配布ファイルは [Releases](https://github.com/SMYKUHI/MY-copilot/releases) の Assets にある `MY-copilot-v*.zip` を選んでください。展開後は README.md を参照してください。

## 更新手順

Git、Python 3、認証済み GitHub CLI を使用します。以下は既存リリース v1 への登録例です。

1. 配布元のローカルコピー（例 `../source`）を最新版に更新し、HEAD と変更内容を確認します。新規ファイルは審査してから `release-files.txt` に追加します。初期 Excel の変更時は、案件・タスク・学習規則が空であること、マスターの内容、隠しシートや作成者情報の有無を確認します。確認済みの初期ファイルだけを対象に、配布元で `sha256sum initial/*.xlsx` を実行し、結果をこのリポジトリの `initial.sha256` に反映します。
2. このリポジトリの main で `python3 release.py ../source v1` を実行します。指定した通常ファイルだけを HEAD から読み取り、連絡先や認証情報の一部の形式を検査し、スキル ZIP 内のテキストと共有ファイルの一致、初期 Excel のハッシュを検査します。
3. 生成した ZIP を展開し、実名、顧客情報、社内情報、認証情報などがないか必ず目視確認します。自動検査だけではすべて検出できません。
4. 確認済み ZIP の SHA-256 を指定し、`python3 release.py ../source v1 --publish <SHA256>` を実行します。再生成した ZIP が一致した場合のみ添付します。同名ファイルは上書きしません。

### GitHub Actions 経由で登録する場合

手順 4 の代わりに下記を実行します。専用ブランチに ZIP が公開されるため、必ず手順 3 の後に実行してください。通常の main の更新では配布されません。

```bash
git switch -c release-assets/v1
echo '確認済みのSHA256をここに記入' > reviewed.sha256
sha256sum MY-copilot-v1.zip
# 表示値が reviewed.sha256 と一致することを確認
git add -f MY-copilot-v1.zip reviewed.sha256
git commit -m "Attach reviewed v1 package"
git push origin HEAD
git switch main
```

Actions の「Attach reviewed ZIP」でアップロードと再ダウンロードの照合結果を確認します。

### 同じタグの ZIP を更新する場合

例として v0 を更新する場合は、手順 1〜3 のタグを v0 に変更します。生成した ZIP は配布ブランチへの切り替え前にリポジトリの外へ移動します。既存の配布ブランチに main の変更を取り込み、旧版の SHA-256 を指定してから新版を登録します。

```bash
git switch release-assets/v0
git merge --no-edit main
cp reviewed.sha256 previous.sha256
cp ../MY-copilot-v0.zip ./
echo '確認済みの新版のSHA256をここに記入' > reviewed.sha256
git add MY-copilot-v0.zip previous.sha256 reviewed.sha256
git commit -m "Update reviewed v0 package"
git push origin HEAD
git switch main
```

公開中の同名ファイルが指定した旧版と一致した場合のみ、Actions が新版を仮名でアップロードして照合します。名前を切り替え、元のファイル名で再度照合してから旧版の添付を削除します。過去の ZIP は配布ブランチの履歴に残ります。
