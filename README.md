# RPV overview

(codex により実装, RPV の usd ファイルは CC-BY 4.0 License. https://github.com/Qualot/fukushima_daiichi_solidworks/ を基に Blender で編集・変換したファイル)

RTX GPU と NVIDIA ドライバ、uv がある環境で、RPV.usdc と同じディレクトリから実行します。検証環境は Linux x86_64、RTX 4090、Python 3.11 です。Debian では libegl1、libgl1、libopengl0 が必要です。

```sh
sh run.sh
```

初回はシェーダーのコンパイルに時間がかかります。出力は RPV_overview.png と prims.txt です。元の USDC は変更しません。外部照明テクスチャがないため、ドームと平行光源を使用します。

## overview.yaml

- resolution は出力の幅、高さをピクセル単位で指定します。
- supersample は縦横の描画倍率です。GPU メモリが不足する場合は 1 に下げてください。
- camera.target はモデル座標での注視点です。Z が上です。
- azimuth は −Y 側から +X 側へ回る角度、elevation は水平面からの仰角です。単位は度です。
- height は正投影の縦の表示範囲です。大きくすると余白が増えます。
- alpha に Prim 名または prims.txt の絶対パスを指定します。0 は非表示、1 は不透明で、未指定は 1 です。親を指定すると子にも適用します。子の指定を優先し、同じ階層では絶対パスを優先します。
- 同じ不透明度の部品を一緒に ovrtx で描画し、各グループの最前面をピクセルごとに奥行き順に合成します。同じ値の部品が重なっても濃くなりません。値の種類を増やすと描画回数とメモリ使用量が増えます。

## 部品別の出力

```sh
sh run.sh variations/RPV_pipes_and_container.yaml
# 5 枚をまとめて再生成
for f in variations/*.yaml; do sh run.sh "$f" || exit 1; done
```

引数を省略すると従来どおり overview.yaml を読み、RPV_overview.png を生成します。各バリエーションは設定ファイルと同じ場所に同名の PNG を出力します。全画像のカメラと解像度は共通です。

各 YAML の alpha では /root を 0 にして全体を隠し、必要な部品だけ表示します。Prim 名の * は任意の文字列に一致します。Shroud_head_assembly_1 には Shroud_head_1 と Jet_separator_1 が含まれます。
