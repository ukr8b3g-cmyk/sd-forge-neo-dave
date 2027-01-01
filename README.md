# DAVE for Forge Neo

[日本語はこちら](#japanese) · [Download v0.2.0](https://github.com/ukr8b3g-cmyk/sd-forge-neo-dave/releases/download/v0.2.0/sd-forge-neo-dave-v0.2.0.zip)

**Forge Neo only.** This is an independent fork of [sorryhyun/ComfyUI-Anima-DAVE](https://github.com/sorryhyun/ComfyUI-Anima-DAVE/tree/38d03029adaf6b5f9a314e4563f4932640608fe3), adapted for Forge Neo. It supports Anima and MOSS-Image. ComfyUI, reForge and other WebUI builds are outside this fork’s scope.

DAVE helps vary framing and poses across seeds when a prompt keeps producing similar compositions. It attenuates the spatial mean of selected transformer features during early sampling. Try the same seed with DAVE off and on, then compare several seeds. Check hands, text and clothing as details can change.

## Installation

In **Extensions → Install from URL**, paste the following URL, click **Install**, then restart Forge Neo.

```text
https://github.com/ukr8b3g-cmyk/sd-forge-neo-dave.git
```

Alternatively, run this command inside Forge Neo’s `extensions/` directory and restart.

```sh
git clone https://github.com/ukr8b3g-cmyk/sd-forge-neo-dave.git
```

For a ZIP install, extract the release ZIP into `extensions/` so that `extensions/sd-forge-neo-dave/scripts/dave_neo.py` exists. Use one installation method. To update a Git installation, run `git pull --ff-only` inside the extension folder. For a ZIP installation, replace the extension files with the new release. Restart Forge Neo after updating.

## Usage

Place the extension folder under Forge Neo's extensions directory and start Forge Neo. Uses Forge's PyTorch and NumPy. No additional weights are required.

- Check **DAVE** in txt2img or img2img, expand the row and choose a **Preset**. Each tab has its own controls. Adjust **Strength** from 0 to 1 in steps of 0.01. Zero skips DAVE.
- Moving the slider switches to **Custom** and keeps the preset’s early step fraction. Selecting **Custom** from the menu loads the saved custom strength and fraction. Changes here apply to the current session.
- To change the defaults, open **Settings → Extensions → DAVE**, click **Apply settings** after editing and reload the UI. Auto follows Forge localization. A fraction of 0 enables every step. A positive fraction requires the sampler’s `sampling_sigmas` schedule and rounds to the nearest step with a minimum of one.
- The orange button changes the startup default and the current checkbox together. Manually checking DAVE affects only the current session. Startup defaults are initially off and saved separately for each tab beside the active Forge settings file.
- Hires.fix uses DAVE only for the initial generation unless explicitly enabled for the high-resolution pass.
- Automatic block selection uses Anima blocks 8–18 or MOSS-Image layers 19–30. MOSS text, appended reference tokens, reference KV preprocessing and 18 excluded channels are preserved. Custom ranges are zero-based and inclusive. Incompatible models and invalid ranges are skipped.

| Preset | Strength | Early step fraction |
| --- | ---: | ---: |
| Subtle | 0.10 | 0.06 |
| Balanced (default) | 0.30 | 0.06 |
| Creative | 0.15 | 0.10 |
| Strong | 0.50 | 0.10 |

These are starting points. Balanced uses the upstream defaults. The other presets are local choices.

## Integration

Forge PNG Info records settings after DAVE is successfully applied. Explicit DAVE True/False metadata restores the current checkbox without changing the saved startup default. Missing or unrecognized DAVE metadata leaves the current checkbox unchanged; older images without the field cannot distinguish OFF from a skipped or missing DAVE installation. PNG Info restores the preset, strength and early step fraction when present. Other settings use Forge's overrides. X/Y/Z Plot offers DAVE Enabled, Preset, Strength and Tau. Numeric axes override the corresponding preset values.

API example for the always-on script

```json
{"alwayson_scripts":{"DAVE":{"args":[true]}},"override_settings":{"dave_preset":"Custom","dave_strength":0.15,"dave_tau":0.1}}
```

## Compatibility and credits

The original release was tested on Forge Neo 2.34 with anima-Luc_v4 and Moss-Luc-v4-int8 using Euler / Simple, 20 steps and CFG 3. All four presets and OFF were tested at one fixed seed. This verifies activation and reproducibility for that setup. The best preset depends on your prompt and model.

The masks and attenuation math come from [Seunghyun Ji’s original node](https://github.com/sorryhyun/ComfyUI-Anima-DAVE) v0.2.2, © 2026 Seunghyun Ji, [MIT license](LICENSE). This fork replaces the ComfyUI entry point with Forge Neo sampling hooks, controls, presets and settings. [DAVE research project](https://github.com/daheekwon/DAVE)

---

<a id="japanese"></a>

## DAVE for Forge Neo 日本語ガイド

[English](#dave-for-forge-neo) · [v0.2.0 の ZIP をダウンロード](https://github.com/ukr8b3g-cmyk/sd-forge-neo-dave/releases/download/v0.2.0/sd-forge-neo-dave-v0.2.0.zip)

**Forge Neo 専用の拡張機能です。** [sorryhyun 氏の ComfyUI-Anima-DAVE](https://github.com/sorryhyun/ComfyUI-Anima-DAVE) をフォークし、Forge Neo 向けに移植しました。対応モデルは Anima と MOSS-Image です。ComfyUI、reForge、その他の WebUI は対象外です。

同じプロンプトで Seed を変えても似た構図が続くときに、人物の向きや画角に変化を出しやすくします。生成初期にモデル内部の特徴量の空間平均を弱める仕組みです。まず同じ Seed でオンとオフを比較し、次に複数の Seed で試してみてください。手や文字、衣装の細部も変わることがあります。

### インストール

**Extensions → Install from URL** に以下の URL を貼り付け、**Install** を押して Forge Neo を再起動します。

```text
https://github.com/ukr8b3g-cmyk/sd-forge-neo-dave.git
```

手動で導入する場合は、Forge Neo の `extensions/` フォルダーで次のコマンドを実行し、再起動します。

```sh
git clone https://github.com/ukr8b3g-cmyk/sd-forge-neo-dave.git
```

ZIP 版は `extensions/` に展開し、`extensions/sd-forge-neo-dave/scripts/dave_neo.py` があることを確認して再起動します。導入方法はどれか一つを選んでください。追加のモデルやライブラリは不要です。

Git 版の更新は拡張フォルダー内で `git pull --ff-only` を実行します。ZIP 版は新しい配布ファイルに差し替えます。更新後は Forge Neo を再起動してください。

### 使い方

1. txt2img または img2img で **DAVE** にチェックを入れ、見出しを開いて **プリセット** を選びます。
2. **適用強度** は 0～1 の範囲で 0.01 刻みに調整できます。0 では補正しません。スライダーを動かすと、適用割合を保ったまま **Custom** に切り替わります。メニューから **Custom** を選ぶと、設定画面に保存した強度と適用割合を読み込みます。
3. 生成画面での変更はタブごとに独立し、そのセッションだけに反映されます。初期値を変える場合は **Settings → Extensions → DAVE** で設定し、**Apply settings** を押して UI を再読み込みしてください。表示言語の Auto は Forge の言語設定に従います。
4. オレンジ色のボタンは、次回起動時と現在のチェック状態を同時に切り替えます。チェックだけを手動で変えても起動設定は変わりません。初期値は両タブともオフで、起動設定は Forge の設定ファイルと同じ場所にタブ別に保存されます。

| プリセット | 適用強度 | 生成初期に適用する割合 |
| --- | ---: | ---: |
| Subtle | 0.10 | 0.06 |
| Balanced（既定） | 0.30 | 0.06 |
| Creative | 0.15 | 0.10 |
| Strong | 0.50 | 0.10 |

Balanced は元ノードの既定値です。ほかの3種類はこのフォークで追加しました。適用割合を指定するには設定画面で **Custom** の値を変更します。

- 適用割合が 0 のときは全ステップに適用します。正の値ではステップ数に割合を掛けて最も近い整数に丸め、最低1ステップに適用します。サンプラーから `sampling_sigmas` を取得できない場合は、正の割合での補正をスキップします。
- Hires.fix では初回生成だけに適用します。高解像度化にも使う場合は設定で有効にしてください。
- 自動選択の対象は Anima の 8～18 番、MOSS-Image の 19～30 番です。MOSS のテキスト、参照画像のトークンと参照用 KV の前処理、指定の18チャンネルは補正対象から外します。手動指定は 0 始まりで終了番号を含みます。非対応モデルや無効な範囲では補正をスキップします。
- DAVE の適用に成功した場合は PNG Info に設定を記録します。読み込み時に DAVE の明示的な True／False があれば現在のチェックだけを復元し、起動設定は変更しません。DAVE の記録がない場合や認識できない値の場合は、現在のチェックを維持します。古い画像に記録がない場合、オフだったのか、適用がスキップされたのかは区別できません。プリセット、強度、適用割合の記録があれば生成画面に復元し、それ以外の差分には Forge の設定上書きを使います。X/Y/Z Plot は有効状態、プリセット、強度、適用割合に対応し、数値軸がプリセットに優先します。[API の使用例](#integration)

### 動作確認とクレジット

初回リリースでは Forge Neo 2.34 の anima-Luc_v4 と Moss-Luc-v4-int8 で、Euler / Simple、20 ステップ、CFG 3、同一 Seed でオフと全4プリセットの動作を確認しました。構図の変化はモデルやプロンプトによって異なります。

[元ノード](https://github.com/sorryhyun/ComfyUI-Anima-DAVE) v0.2.2 のマスクと補正計算を引き継ぎ、生成処理への組み込み、操作パネル、プリセット、設定画面を Forge Neo 向けに実装しました。© 2026 Seunghyun Ji · [MIT ライセンス](LICENSE) · [DAVE 研究プロジェクト](https://github.com/daheekwon/DAVE)
