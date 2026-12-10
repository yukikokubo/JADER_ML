# シロドシンの副作用報告分析（JADER）

独立行政法人医薬品医療機器総合機構（PMDA）の医薬品副作用データベース（Japanese Adverse Drug Event Report database、JADER）を利用した分析結果です。2026年11月版から、シロドシンが被疑薬として記録された488報告を抽出しました。

[HTMLレポート](silodosin_jader_report.html)を保存し、ブラウザーで開くと手法の解説と図表を読めます。レポートは1つのHTMLファイルで動作します。

## レポートの内容

| 手法 | このレポートで調べたこと |
| --- | --- |
| 決定木 | 転帰不良の報告割合が高い患者背景の組み合わせを探し、別に取り分けた検証データで割合を確かめました。 |
| アソシエーション分析 | 薬剤や有害事象の共報告を集計し、それぞれの報告頻度から見込まれる共報告件数と比較しました。 |
| クラスタリング | 患者背景や有害事象が似た報告をまとめ、有害事象の報告パターンが近い薬剤も比較しました。 |

転帰を判定できた398報告のうち、死亡・未回復・後遺症ありのいずれかを含む報告は100件（25.1%）でした。25.1%の分母は、転帰を判定できた報告数です。実際の発生率や薬剤との因果関係を評価するには、服用者数や患者背景などを含む追加データが必要です。[PMDAのデータ項目と注意事項](https://www.pmda.go.jp/safety/info-services/drugs/adr-info/suspected-adr/0004.html)

## ローカルでレポートを再生成する

1. PMDAの案内から元データを取得し、`pmdacasereport202611/` に `demo202611.csv`、`drug202611.csv`、`reac202611.csv`、`hist202611.csv` を置きます。元データのフォルダとダウンロード用ZIPは `.gitignore` の対象です。[PMDAのデータセット案内](https://www.pmda.go.jp/safety/info-services/drugs/adr-info/suspected-adr/0005.html) · [JADER利用規約](https://www.pmda.go.jp/safety/info-services/drugs/adr-info/suspected-adr/0003.html)
2. Python 3.12の環境で、リポジトリのルートから次を実行します。

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -X utf8 analyze_silodosin.py --data-dir pmdacasereport202611 --output silodosin_jader_report.html
   ```

   macOSやLinuxでの仮想環境のPython実行パスは `.venv/bin/python` です。

集計は [`analyze_silodosin.py`](analyze_silodosin.py)、HTMLの生成は [`silodosin_html.py`](silodosin_html.py) が担当します。

## GitHub Pagesで公開する

### 新しいリポジトリへの初回登録

GitHubで空のリポジトリを作成し、そのURLを `origin` に指定します。以下は作業フォルダをGitリポジトリとして初期化する場合の手順です。

```powershell
git init -b main
git add .gitignore README.md .github/workflows/pages.yml requirements.txt analyze_silodosin.py silodosin_html.py silodosin_jader_report.html
git commit -m "Prepare JADER report for GitHub Pages"
git remote add origin "https://github.com/OWNER/REPOSITORY.git"
git push -u origin main
```

### Pagesの設定

1. リポジトリの **Settings → Pages → Build and deployment → Source** で **GitHub Actions** を選びます。[GitHub Pagesの公開元設定](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
2. **Actions → Publish JADER report → Run workflow** からデフォルトブランチを指定して実行します。公開URLは **Settings → Pages** で確認できます。

[公開ワークフロー](.github/workflows/pages.yml)は既存のHTMLを `index.html` として配置します。デフォルトブランチにHTMLまたはワークフローの変更をプッシュすると、公開内容が更新されます。
