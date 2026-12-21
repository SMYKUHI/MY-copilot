# MY-copilot

配布ファイルは [Releases](https://github.com/SMYKUHI/MY-copilot/releases) の Assets にある `MY-copilot-v*.zip` を選んでください。展開後は README.md を参照してください。

## 更新手順

Git、Python 3、認証済み GitHub CLI を使用します。以下は既存リリース v1 への登録例です。

1. 配布元のローカルコピー（例 `../source`）を最新版に更新し、HEAD と変更内容を確認します。新規ファイルは審査してから `release-files.txt` に追加します。
2. このリポジトリの main で `python3 release.py ../source v1` を実行します。指定した通常ファイルだけを HEAD から読み取り、連絡先や認証情報の一部の形式を検査し、内包 ZIP の内容を元ファイルと照合します。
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
