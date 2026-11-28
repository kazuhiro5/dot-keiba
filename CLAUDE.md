# 引き継ぎメモ（Claude Code向け）
- 単一の `index.html`（素のHTML/CSS/JS、ビルドなし）。
- 構成：`Host`（親iPadの役割：start / nextRace / submit / run / finish、`send()` で `card/odds/frame/result` を配信）、`IPad`（canvas描画。`ipadOn` でデモ表示を切替）、スマホ画面関数 `showJoin/showLobby/showCard/showOdds/startBoard/showFrame/showResult/showFinal`。
- メッセージ種別：`card`（出馬表）`odds`（確定オッズ）`frame`（70msごとの順位）`result`（着順・配当・持ち金）。この形のままPeerJSに載せる想定。
- オッズはパリミュチュエル（合計÷その馬の合計、小数1桁切り捨て）。配当は10円未満切り捨て。
- 未決定事項は仕様書9章（展開システム、人数上限など）。
