# scans/

保存した頭（スキャン）を置く場所。ここのファイルは git に入れない（顔の形と色を含むため）。

- `index.json` … ボタンの一覧。例: `[{"id":"kodama","label":"kodama","file":"kodama.json","date":"2026-12-20"}]`
- `<名前>.json` … ページの「スキャンを保存」で書き出したファイル（format: head3d-scan-1）

人を増やすときは、書き出したファイルをここに置き、`index.json` に1行足す。
