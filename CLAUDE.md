# 引き継ぎメモ（Claude Code向け）
- `index.html`（素のHTML/CSS/JS、ビルドなし）＋ `sprites.js`（馬の絵のデータ。`python tools/make_horse.py` で作り直す。手で書き換えない）。
- 構成：`Host`（親iPadの役割：start / nextRace / submit / run / finish、`send()` で `card/odds/frame/result` を配信）、`IPad`（canvas描画。`ipadOn` でデモ表示を切替）、スマホ画面関数 `showJoin/showLobby/showCard/showOdds/startBoard/showFrame/showResult/showFinal`。
- メッセージ種別：`card`（出馬表）`odds`（確定オッズ）`frame`（70msごとの順位）`result`（着順・配当・持ち金）。この形のままPeerJSに載せる想定。
- オッズはパリミュチュエル（合計÷その馬の合計、小数1桁切り捨て）。配当は10円未満切り捨て。
- 未決定事項は仕様書9章（展開システム、人数上限など）。
- レースの描画：`frame` を受け取ったら位置を覚えるだけで、`IPad.startLoop` が requestAnimationFrame で前後の位置を補間して描く。脚のコマは進んだ距離で決める（1レース40完歩）。馬の絵は出馬表（`card`）の時に馬ごとに作って取っておく。
- 重さ（PCのChrome・8頭・32x32を4倍・土ぼこり込み）：1回の描画 平均約1.2ms・最大4.9ms。`window.dotKeibaPerf` で見られる。iPad実機は未測定。
- 64x64はオーナーが「画質が良すぎて気持ち悪い」として32x32に戻した（2026-11-28）。細かくしすぎない。
