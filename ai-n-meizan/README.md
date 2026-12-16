# AI-n名山 v14

[全国ランキング](https://kamameshi-kobun.com/ai-n-meizan/) は、旧版から引き継いだ全103,536候補の評価です。新五百名山は暫定同定の445件（通常候補422、代表峰等23）を使用。未割当56件があり、501件との完全一致は主張しません。山名が空の地点には座標を表示します。登録県のない54座を含みます。所属0は未設定です。県境は複数所属を許容します。

## 教師と検証

S1〜S5 は日本百名山、二百名山、三百名山、山と溪谷社の新五百名山、『日本の山1000』の順に集合和を取った100、199、300、446、1,026座です。旧版の教師層7、6、5と千名山の旧照合表978地点を使い、旧四百〜六百名山の層を除外しました。新五百名山には地域・山域・山名と別名・座標等を使用。国師ヶ岳と北奥千丈岳に対応する別々の候補がなかったため北奥千丈岳を採用し、国師ヶ岳は保留しました。山頂の対応には誤りが残り得ます。

[検証記録](data/validation.json) は採用した集合への学習内適合を示します。全階層で適合率と再現率は1、最小マージンは0.157405622です。原資料の完全な再現や汎化性能の評価ではありません。全国順位はスコア降順、同点時はID昇順。今回同点はありません。県内順位は各所属内で全国順を維持します。

## 復元・再学習

リポジトリを取得し、ai-n-meizan/research で以下を実行します。Linux、uv、Python 3.13で作業しました。公開時点のデータはチェックサム検証のため変更前に復元してください。

```sh
uv sync --frozen --extra meizan
uv run --frozen --extra meizan python restore.py
# 再学習するときのみ
OPENBLAS_NUM_THREADS=1 uv run --frozen --extra meizan python select_features.py
uv run --frozen --extra meizan python train_model.py
uv run --frozen --extra meizan python validate_model.py
```

restore.py は全ファイルのSHA-256、公開モデルによる再計算値・順位・教師集合を確認し、候補、可視性、全26列、モデル、探索履歴を復元します。元の地形データは不要です。再学習は新しい入力ハッシュで探索DBを作成します。data/rN.json.gz は順位順2,500件単位のUTF-8 JSON。行は ID、山名、緯度、経度、標高、P、I、補正Jut、国内・全球面積、所属コード配列、評価、全国順位、所属別順位配列、教師レベル（上位5〜非教師0）。対応する xN.bin.gz は同じ順序のリトルエンディアンfloat64、26列の行優先行列です。列名は meta.json にあります。モデルは model.json.gz、探索履歴は aic.json.gz。公開用の学習ラベルは adopted.json にも収録しています。履歴の cols は0始まりです。

grid.py、compute_visibility.py、assemble_features.py、prepare_teachers.py、adopt.py、audit_recovery.py、export_site.py は原データからの作業記録です。実行には非公開の回収資料、旧サイトのデータ、元の作業ディレクトリ構成が必要です。旧研究ファイルには暫定コードが含まれます。地形・教師原資料の再配布は行いません。取得先と原ファイルの照合情報は input_hashes.json に記録しました。

## 記述子とモデル

基本23列はv2の自然対数中心化値。H、P はm、Iと鞍部距離Lはkm。最高峰の学習用Iは1 km。Lの下限は0.03 km、鞍部座標欠落5座は有効距離の対数中央値で補正（今回Lは不採用）。Nは自己を含む指定半径内の座数、AとMは標高平均・最大値。Relief（m）、Volume（m·km²）、Exposure、Slope（無次元）は山頂・鞍部から16方位に補間した周辺地形に基づきます。可視性3列は新計算値のlog1p。全列を全国平均と母標準偏差で標準化します。

Terrarium z7 の X107〜116、Y45〜55に周辺31枚を追加。陸域407,517セル、緯度を考慮した面積378,297 km²。負標高を0 mとし、半径6,371 km、屈折なし、方位0.5°・距離500 mの大円上を双線形補間。国内は正仰角で遮蔽補正Jutが正のセルのみ。観測点直前500 mを除きます。全球は海と見下ろしを含む球面扇形環の積分。山頂と標高9,000 mの両地平線距離の和を上限とし、その高度上限でも遮蔽勾配に届かない方向を打ち切ります。試験7座の細密条件（0.25°、250 m）との最大相対差はJut 44.8%、国内2.6%、全球7.7%。実測誤差の上限ではありません。

順序ロジスティック回帰でWald後退、3初期点の追加・削除・交換を最大3回行いました。834集合中最小の代理AICは6884.052122（16係数＋閾値5）。全探索ではなく、RBF自体のAICではありません。採用した16列のうちP、I、Jut_area、A_vis、GlobalAvisだけを非負重みの単調ゲートに入力し、残りを符号制約のないRBFに入力。スコアはゲートとsoftplus出力の積です。ゲート下限0.35、RBF中心4,731、長さ尺度0.65。教師層と順序回帰の予測子から訓練目標を構成し、全国の誤差の大きな非教師候補を反復追加しました。推論には教師とIDを使いません。SHAPは全国から一様抽出した16背景と順逆32経路を用いてスコアに対する加法性を検査します。

## 利用条件

FABDEM © University of Bristol / Fathom。派生ランキングは [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) で非商用提供します。標高は [Mapzen Terrain Tiles](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)（NOAA ETOPO1、NASA SRTM等）を加工。山名と照合には国土地理院「日本の主な山岳標高」、[map-jpn-org](https://github.com/anineco/map-jpn-org)、[GeoNames](https://www.geonames.org/)（CC BY 4.0）、旧AI-n名山を使用。[山と溪谷社の新五百名山](https://www.yamakei.co.jp/products/2826901626.html) は掲載番号を参照し、原リストは転載しません。

## 地図と複数地域

都道府県と市区町村は地図と一覧の両方から追加・解除できます。市区町村モードでは、都道府県を開いてから区域を選択します。政令指定都市全体は一覧から選べます。複数地域は和集合で、矩形はその範囲との共通部分です。地域内順位は山名検索や表示数の制限前に全国スコア降順で付け直します。全国スコアと全国順位は維持します。

旧サイトの [都道府県](https://ai-n-meizan.ripeoak128.chatgpt.site/prefectures.json)、[市区町村](https://ai-n-meizan.ripeoak128.chatgpt.site/municipalities.json)、[所属](https://ai-n-meizan.ripeoak128.chatgpt.site/municipality-membership.json)、[候補](https://ai-n-meizan.ripeoak128.chatgpt.site/all-summits.json) を old- を各ファイル名の先頭に付けて保存し、research/regions.py にその保存ディレクトリを指定すると、地域データを再構築できます。旧サイトの[簡素化境界](https://github.com/mu373/election-202602-shugiin/blob/main/web/public/data/municipalities.geojson)と約500 mの近接判定を引き継ぎました。政令指定都市20市を含む1,925区分で、市区町村未登録は28座。所属は公開順位ではなく山頂IDで引きます。
