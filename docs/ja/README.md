<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Ren'Py ゲーム翻訳ツールのロゴ">

# Ren'Py ゲーム翻訳ツール

**ビジュアルノベルの中国語化を一か所で進められる AI 翻訳環境**
<br>
<sub>ゲームの読み込みと自動展開、人物像や文脈を踏まえた翻訳、更新時の訳文の引き継ぎから、コンパイルエラーの自動修復とパッケージ出力まで</sub>

<br>

[![最新バージョン](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=%E6%9C%80%E6%96%B0%E3%83%90%E3%83%BC%E3%82%B8%E3%83%A7%E3%83%B3)](https://github.com/yschdxm/renpy-translator/releases)
[![累計ダウンロード数](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=%E7%B4%AF%E8%A8%88%E3%83%80%E3%82%A6%E3%83%B3%E3%83%AD%E3%83%BC%E3%83%89%E6%95%B0)](https://github.com/yschdxm/renpy-translator/releases)
[![対応プラットフォーム](https://img.shields.io/badge/%E5%AF%BE%E5%BF%9C%E3%83%97%E3%83%A9%E3%83%83%E3%83%88%E3%83%95%E3%82%A9%E3%83%BC%E3%83%A0-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py エンジン](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-%E9%96%8B%E7%99%BA%E3%82%92%E6%94%AF%E6%8F%B4-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[よくある悩み](#このツールが必要な理由) · [主な機能](#主な機能一覧) · [翻訳の流れ](#5-ステップで中国語化) · [ダウンロード](#クイックスタート) · [使い方ガイド](guide.md) · [開発と構成](#開発と技術構成) · [開発を支援](#-開発を支援)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Ren'Py ゲーム翻訳ツールのデモアニメーション" width="100%">
</picture>

</div>

**インポート**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**エクスポート**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (試験機能)

Android 用の ZIP をすべて展開し、README.txt に従って APK をインストールします。初回起動時にフォルダーを選ぶか、すべての .rtdata ファイルをまとめて選択してください。インストール手順とアプリ内の分割ファイル選択の案内はプロジェクトの翻訳先言語で表示されます。システムのファイル選択画面は端末の言語で表示されます。

- **元の構成の ZIP**　成功すると同名のファイルを置き換えます。
- **プラットフォーム別に作成**　各環境の成果物をバッチ別に保存します。

<br>

## このツールが必要な理由

従来の方法で Ren'Py のビジュアルノベルを中国語化すると、作業の 80% が**展開エラー、不自然な機械翻訳、更新に伴うやり直し、書き出したゲームの強制終了**への対応に費やされることがあります。本ツールは翻訳の各段階で生じるこうした悩みを解決するために設計されています。

| 従来の Ren'Py 中国語化での悩み | Ren'Py ゲーム翻訳ツールでの解決方法 |
| :--- | :--- |
| **展開と環境構築が難しい**<br>`.rpa` アーカイブ、ソースのない `.rpyc`、Ren'Py 7.x / 8.x SDK のバージョン不一致 | **フォルダーの選択または ZIP のドロップでプロジェクトを作成**。エンジンを自動判別し、一致する SDK を優先してダウンロード。展開と逆コンパイルも自動で行います。 |
| **機械翻訳で没入感が損なわれる**<br>人名や固有名詞が統一されず、どの人物も同じ口調になる | **文脈を踏まえた AI 翻訳**。1 回の呼び出しで人名の翻訳と性格や口癖の分析を実行。用語集を自動で蓄積し、バッチごとに必要な用語を渡してトークンを節約します。 |
| **翻訳漏れと書き出し後のクラッシュ**<br>`_()` のないボタンの翻訳漏れ、単独の `%` によるエラー、英字フォント固定による文字化け | **埋め込みテキストの検出とコンパイルエラーの修復**。ソースをローカルで走査し、必要に応じて AI で確認。単独の `%` のエスケープとフォント置換を行い、書き出し時に SDK で検証しエラーの自動修復を試みます。 |
| **更新で翻訳がやり直しになる**<br>新版が出るたびに何万行もの既存訳を対応付け直すのが難しい | **「バージョン更新」で既存プロジェクトを更新**。原文の一致で訳文を引き継ぎ、軽微な変更はあいまい一致で仮入力して確認リストを生成。失敗やキャンセル時は旧版に戻します。 |
| **大量翻訳の管理とウィンドウを閉じた際の中断**<br>画面を閉じると作業が止まる、深夜の API 割引を活用できない、AI アシスタントに任せにくい | **3 種の操作環境、予約タスク、MCP 直接接続**。トレイ、デスクトップ、WebUI から独立してサービスが動作。日付をまたぐ予約や Claude Code、Cursor からの操作に対応します。 |

---

## 主な機能一覧

新規プロジェクトでは簡体字中国語と繁体字中国語を含む 41 種類の翻訳先を選べます。翻訳先はプロジェクトごとに固定され、同じ元ゲームのバックアップから複数の翻訳版を作れます。表示言語はシステムに合わせるか手動で選択します。プロンプトは表示言語と翻訳先に合わせて規則を読み込みます。旧カスタムテンプレートは初回使用時に確認して引き続き使用できます。

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="5 つの主な機能一覧" width="100%">
  </picture>
</div>

<br>

### ストーリー分岐図と人物相関図（実験的機能）

翻訳と書き出しに加え、大規模なビジュアルノベルを把握するための 2 つの表示機能があります。

- **ストーリー分岐図**。スクリプトの選択肢、ジャンプ、呼び出し、復元可能な動的遷移を静的に解析し、AI が各シーンを要約します。カードにサムネイルと翻訳状況（`緑=完了` / `黄=一部` / `灰=未翻訳`）を表示。エンディングへの移動、検索結果の経路の自動展開、ファイル別の絞り込み、差分更新に対応します。
- **人物相関図**。AI が台詞から所属と人間関係を推定。所属別の絞り込み、共演を示す線の切り替え、手動の追加・編集・削除に対応し、再計算時も手動の関係は保持します。人物カードに顔画像と関係一覧を表示します。
- **エンジン描画（実験的機能）**。既定では Pillow でサムネイルと立ち絵を合成します。有効にするとゲームのコードを実行するため、信頼できるゲームだけで使用してください。ゲームの Ren'Py エンジンを使ってサンドボックス内で再生し、ATL アニメーション、layeredimage の多層立ち絵、CG を描画します。

> [!WARNING]
> **実験的機能について**。分岐図は静的解析と AI の要約から作成し、相関図は AI が台詞から推定します。**十分な検証は済んでおらず、実際のストーリーや関係と一致する保証はありません**。参考用の表示で、翻訳や書き出しには影響しません。
> エンジン描画は特に実験的な機能です。初期化を大幅に変更したゲームでは描画に失敗したり、表示が不完全になったりします。失敗時は自動で切り替えずエラーを表示します。いつでも無効にして Pillow 合成に戻せます。

<details>
<summary><b>📋 全機能の詳細を表示（プロジェクト管理 / 翻訳と校正 / AI モデル / タスク診断）</b></summary>

<br>

- **プロジェクト管理**
  - ホームのプロジェクト一覧から複数のプロジェクトを同時に開き、それぞれ独立したタブで作業できます。2 つのプロジェクトを並べて見るには、プロジェクトのタブをウィンドウの外にドラッグするか、`Ctrl+Shift+M` を押します。`Ctrl+Shift+Alt+M` を押すと、現在のタブをメインウィンドウに戻せます。
  - 既定では全体のモデルを使用します。プロジェクトの「翻訳モード」で別の設定を指定できます。指定した設定を削除した場合は、次のリクエストを送る前に選び直してください。
  - プロジェクトのタブを別のウィンドウのタブバーにドラッグすると、そちらに移動します。サブウィンドウの最後のタブを移動または閉じると、そのウィンドウも自動的に閉じます。ローカルでは下書きが自動保存され、「保存」を押すとプロジェクトに反映されます。
  - プロジェクトの更新、名前の変更、削除を行う前に、変更を保存してそのプロジェクトのタブを閉じてください。
  - ゲームフォルダーまたは ZIP からプロジェクトを作成。`.rpa` を自動展開し `.rpyc` を逆コンパイル（ソースがない場合のみ `unrpyc` が必要）。
  - Ren'Py 8.x / 7.x を自動判別し、エンジンバージョンに完全一致する SDK がなければダウンロード。一致する版を取得できなければ同じメジャーバージョンの最新の SDK に切り替え、タスクログに記録。
  - 翻訳先の既存訳を自動検出して処理方法を確認し、SDK テンプレートとの重複取り込みを防止。
  - プロジェクト一式の書き出しと取り込み。翻訳先が同じプロジェクト間では原文で照合して訳文を再利用し、競合を個別に比較。
- **人名翻訳と人物分析**
  - 人物定義を自動抽出（`DynamicCharacter` とプレイヤーが変更できる名前のプレースホルダーを含む）。
  - 空欄のまま進めたときの既定名を検出できた場合、その名前だけを翻訳し、プレイヤーが入力した名前はそのまま表示します。
  - 1 回の AI 呼び出しで名前の翻訳と性格、口調、翻訳の提案を分析。長い台詞を自動分割し、モデルのコンテキストウィンドウに応じてバッチサイズを調整。
- **文字列と会話の翻訳・校正**
  - 検索、状態別の絞り込み（すべて / 未翻訳 / 翻訳済み / 失敗）、ページ送り、並べ替え、人物別の絞り込み。
  - 複数行編集、絞り込んだ範囲のプレビューと一括置換、複数選択または行単位で訳文を消去して未翻訳に戻す操作。
  - 1 件、選択項目、このページ、すべての未翻訳項目、絞り込み結果、指定した人物などを翻訳。開始前に確認し、いつでも停止可能。
  - 3 種の翻訳モード（全情報を使う詳細、用語・人名・提案を使う軽量、バッチのみ）の切り替えと 5 種の文脈設定。
  - 文体ガイドを手書きするか、台詞のサンプルから AI で生成。用語集では用語の追加・削除・編集、抽出元の確認、登録方法による絞り込みができます。
  - 埋め込みテキストの抽出では、画面表示用に渡される固定文字列を追跡し、ソースコードの前後を確認してから翻訳テーブルに登録できます。
- **ゲームの書き出し**
  - 会話と文字列の訳文を反映し、人名の `translate python` 上書きブロック、翻訳用フォント（`font_replacement_map` を含む）、言語選択機能を追加。
  - Ren'Py の `%` 書式に自動対応（単独の `%` はエスケープし、`strftime` と `%(name)s` は保持）。
  - 逆コンパイルした `.rpy` を自動削除し、元のバイトコードで実行。元のバイトコードのバックアップがない旧プロジェクトでは、SDK で再コンパイルしたバイトコードをエクスポートするゲームに同梱し、画面とログで知らせます。
- **AI モデル設定**
  - OpenAI 互換 API や Anthropic Messages などのプロトコルに対応（DeepSeek、GPT、Claude、OpenRouter、OpenCode Go など）。進行中のタスクを止めずに設定を即時切り替え。「接続テスト」に対応。
  - 思考モードは既定 / 有効 / 無効の 3 段階（DeepSeek V4、GLM、豆包などの互換 thinking パラメーターに対応）。温度が空欄なら送信しません。
  - OpenCode Go（`opencode.ai`）には固定の `x-opencode-session` セッションヘッダーを自動追加。
  - 環境設定でアプリ情報を表示し、GitHub Releases の更新を手動で確認できます。起動時にバックグラウンドで自動確認することもできます。
- **タスクと診断**
  - 長時間タスクはバックグラウンドで保存され、SSE ログをリアルタイムで確認できます。ホームのサイドバーからタスクセンターを開き、タブバーでテーマを切り替えます。プロジェクトにはタスクドロワー、ステータスバー、実行中バッジがあります。再読み込みや再起動後は自動で再接続し、履歴を再生します。
  - ホームに戻ったりプロジェクトのタブを閉じたりしても、バックグラウンドタスクは続行されます。
  - 進捗バーの下のログには、処理段階、バッチ、結果が時刻とともに表示されます。実行中のタスクと競合する新規タスクや通常の編集は拒否されます。モデルによる翻訳中も訳文を手動で保存できますが、対象の訳文を一括消去するなど、データを失う操作はできません。実行中のタスクが終了してから再試行してください。
  - 15 種類のタスクを予約できます。埋め込みテキストの自動スキャンはローカルのルールだけを使い、モデルの呼び出しも確認操作も不要です。元のゲームのバックアップ検証では、対象プロジェクトにすでに紐付けられたバックアップだけを確認します。
  - 対話型タスクは既存訳の検出や埋め込みテキストの確認で一時停止でき、再読み込み後にダイアログを再表示。
  - 「現在のバッチ完了後に停止」と「今すぐ中止」を選べます。中止後も送信済みのリクエストは課金される場合があります。再試行は、範囲を確認できた元のタスクの未完了項目に限ります。
  - 台詞や UI テキストの一括翻訳中に応答ストリームが切れると、自動で再試行します。各リクエストは初回を含めて最大 3 回で、重複して課金される場合があります。最初の応答待ちや出力待ちでタイムアウトすると、タスクは停止します。
  - 使用量はモデル、トークン種別、プロジェクト別に推移を表示。時間帯別料金と過去の費用の再計算に対応し、リクエストログで詳細を確認。アプリログはキーワード、レベル、モジュールで絞り込みでき、既定の保存期間は 30 日。
  - **ホーム → 設定 → 使用量統計 → クォータと予算 · ローカル接続のみ** 予算の警告は通知のみです。厳格な予算管理では、残高不足、単価の未設定、課金上限の未確認のいずれかに該当すると送信を止めます。

</details>

---

## 5 ステップで中国語化

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="中国語化を自動化する 5 ステップ" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> 画面の案内、パラメーターの微調整、埋め込みテキストの確認、MCP クライアントの設定は、図解付きの [**使い方ガイド**](guide.md) をご覧ください。

---

## クイックスタート

### 1. ダウンロードとインストール

[**リリースページ**](https://github.com/yschdxm/renpy-translator/releases) からお使いのシステムに合うインストーラーまたはポータブル版をダウンロードします。

| プラットフォーム | 推奨形式 | 説明 |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | インストーラーは管理者権限が不要で、逆コンパイル環境を同梱。ポータブル版は展開して実行。 |
| **macOS** | `*.dmg` | ネイティブの `.app` 形式（対応アーキテクチャは配布物を参照） |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | `x86_64` と `ARM64` の両方に対応 |

### 2. 最初の 3 ステップ

「ホーム」では、プロジェクトの管理、モデルの設定、使用量とアプリログの確認ができます。

1. **アプリを起動**。システムトレイに常駐します。右クリックで `画面を開く` / `ブラウザーで開く` / `サービスを終了` を選べます。WebUI の既定のアドレスは `http://localhost:7861` です。 **環境設定 → LAN サービス** · 初期状態はオフです。有効にすると HTTPS で接続できます。
   既定では、ローカルサービスは 7861、LAN サービスは 7862 を優先します。優先ポートが使用中またはシステムで予約済みの場合、サービスは空きポートを自動で選び、優先ポートでのアドレスと実際に使用するアドレスを表示します。設定は変わらず、次回のサービス起動時も元のポートから試します。
   LAN の実際の HTTPS アドレスは、LAN サービスの設定で確認してください。MCP はローカルサービスが実際に使用しているポートを使います。アドレスが変わったら、設定画面から新しい MCP の URL をワンクリックでコピーし、外部クライアントの URL を更新してください。
2. **AI モデルを設定**。「モデル設定」でサービス提供元またはカスタム OpenAI 互換 API（DeepSeek、Claude、GPT、OpenRouter、OpenCode Go など）を追加。コンテキストウィンドウと最大出力長を確認し、「接続をテスト」した後、保存して有効にします。
3. **ゲームを取り込んで翻訳**。「プロジェクト管理」でフォルダーを選択、`.zip` をドロップ、または元ゲームのバックアップを使用し、翻訳先を選択。作成時に必要な Ren'Py SDK がダウンロードされます。「パス設定」から事前に手動で入手することもできます。

<details>
<summary><b>📁 データフォルダーの移動と rpyc のみのゲームの逆コンパイルに必要なもの</b></summary>

<br>

#### データフォルダー
- **ポータブル版**。パスの指定がなく、書き込みが可能なら実行ファイルと同じ場所に保存します。更新前に実際のパスを確認し、サービスを終了して完全なバックアップを別途保存してください。
- **インストール版**。Windows では既定で `%LOCALAPPDATA%\renpy-translator` を使用。インストーラーまたは「パス設定 → データフォルダー」で変更できます。移動前に新旧フォルダーとインストール先の外にバックアップを保存してください。再度インストーラーを起動すると既存版を検出し、**同じ場所に更新**（データフォルダーを継続使用）または新規インストールを選べます。インストール時に言語を選べます。初回の既定値は Windows の表示言語で、未対応の場合は英語です。更新時は前回の選択が既定になり、アンインストール時にはインストール時の言語が使われます。Windows ではアンインストール時に既定でデータが保持されます。対話形式では、表示されたフォルダー内のアプリデータ（プロジェクトとローカルバックアップを含む）を確認のうえ削除できます。サイレントアンインストールでは常にデータが保持されます。

#### 逆コンパイルに必要なもの（ソースがない rpyc のみのゲーム用）
- Windows のインストーラーとポータブル ZIP には `unrpyc` と `python-embed` が含まれます。対応するソースのない `.rpyc` を検出した場合だけ使用します。
- 開発環境や部品が不足した旧 Windows ポータブル版では [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4) のソースを展開し、`tools/unrpyc/` に配置します。凍結環境ではさらに [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) を `tools/python-embed/` に展開します。未設定の場合は rpyc のみのゲームのプロジェクト作成時に導入方法を表示します。

</details>

---

## 開発と技術構成

貢献する前に [開発の手引き](../../CONTRIBUTING.md) をお読みください。分離環境での起動、各フォルダーの役割、[フロントエンドと UI](../../contributing/ui.md)、[テスト一覧](../../contributing/testing.md)、[コミットとリリース](../../contributing/delivery.md) を説明しています。

**技術構成**。バックエンドは `FastAPI + SSE + SQLite (Python 3.12)`、フロントエンドは `Vue 3 + TypeScript + Naive UI + Pinia`、`pywebview + pystray` でシステムトレイ、デスクトップウィンドウ、ブラウザーの WebUI に対応。

<details>
<summary><b>🛠️ ソースからの実行とテスト</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**実行モード**（WebUI の既定値は `http://localhost:7861`。環境変数 `PORT` で変更できます。フロントエンドの変更後は `web/` で `npm run build` を再実行してください。）

```bash
uv run python run.py              # トレイモード（既定。画面を自動で開き、開発時はログコンソールも表示）
uv run python run.py --mode gui   # デスクトップウィンドウのみ（閉じてもサービスはバックグラウンドで継続）
uv run python run.py --mode web   # ブラウザーのみを開く
uv run python run.py --mode server # フォアグラウンドサービス（デバッグ用）
uv run python run.py --mode stop  # バックグラウンドサービスを停止
```

**テストの実行**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 クロスプラットフォームのパッケージ作成と CI リリース</b></summary>

<br>

PyInstaller はクロスコンパイルに対応していません。GitHub Actions（`.github/workflows/build.yml`）で `v*` タグのプッシュ時または手動実行時に各プラットフォーム向けのビルドを行います。

```text
renpy-translator-setup-<ver>-windows.exe          Windows インストーラー（Inno Setup）
renpy-translator-<ver>-windows-portable.zip       Windows ポータブル版
renpy-translator-<ver>-macos.dmg                  macOS（.app 形式、アーキテクチャは配布物を参照）
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux 汎用ポータブル版（x86_64）
renpy-translator-<ver>-linux-aarch64.AppImage     Linux 汎用ポータブル版（ARM64）
renpy-translator-<ver>-linux-amd64.tar.gz         Linux ポータブルアーカイブ（x86_64）
renpy-translator-<ver>-linux-arm64.tar.gz         Linux ポータブルアーカイブ（ARM64）
```

> バージョンはタグから自動取得します（例：`v0.3.0` → `0.3.0`）。手動のテストビルドでは `dev` を使用します。

**ローカルビルド（Windows）**

クリーンな作業環境に `staging/tools/unrpyc` と `staging/tools/python-embed` を用意します。ユーザーのプロジェクト、設定、ログを含むポータブルフォルダーでパッケージを作成しないでください。先にインストーラーを生成し、次にポータブル ZIP に解析部品を追加します。依存関係と各プラットフォームの手順は [ビルドワークフロー](../../.github/workflows/build.yml) を参照してください。

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Linux デスクトップの依存関係**。`python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1`（`.deb` / `.rpm` は自動インストールを指定済み）。デスクトップ依存環境がなくてもフォアグラウンドサービスとブラウザーを使用できます。

</details>

<details>
<summary><b>🏗️ 基本設計、プロジェクトツリー、データベースのテーブル構成</b></summary>

<br>

#### 基本設計
- **フロントエンドとバックエンドの分離** · FastAPI REST + SSE. 各ウィンドウは 1 本の SSE 接続で進捗とモデルの出力をリアルタイムに表示します。再接続時は保存済みの履歴を復元し、モデルへのリクエストは再送しません。
- **トレイ常駐**。サービス、デスクトップウィンドウ、ブラウザーは独立したプロセスです。画面をすべて閉じてもバックグラウンドタスクは継続します。
- **タスクの永続化**。タスクとイベントを `data/app.db` に保存し、再接続時に履歴を再生。競合するタスクは同時に実行できません。キャンセルは `cancelled` に統一して `failed` と区別します。
- **SQLite の分離**。各プロジェクトに独立した `project.db` を用意し、WAL モードとインスタンス単位の再入可能ロックで並行読み書きを直列化。訳文は 1 件ずつ保存します。
- **エラー診断**。画面にエラーを表示し、機密情報を除いた状況をアプリログに記録。診断パッケージを必要に応じて書き出せます。
- **データルートの決定**。`rt_home` は `RT_HOME` → OS 側のポインター → アプリ横のポインター → 書き込み可能なポータブルフォルダーまたは OS のデータフォルダーの順に確認します。

#### プロジェクト構成

```text
renpy-translator/
├── run.py                     # 共通エントリーポイント（tray/gui/web/server/stop）
├── renpy-translator.spec      # PyInstaller 設定（遅延読み込み一覧の注釈を含む）
├── installer/                 # Inno スクリプト / RPM spec / desktop / アイコン生成
├── .github/workflows/         # クロスプラットフォーム CI ビルド（health/deep による遅延依存関係のスモークテストを含む）
├── tests/                     # pytest テスト（書き出し修復 / バッチ再試行 / 移行前チェック）
├── server/                    # FastAPI バックエンド
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # タスク履歴、進捗通知、確認、キャンセル、排他制御
│   ├── mcp_service/           # MCP 連携（Streamable HTTP @ /mcp、厳選ツールまたは全ツール）
│   └── api/                   # REST ルート（session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system）
├── web/                       # Vue 3 + Vite + TS + Naive UI フロントエンド
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # UI に依存しないコアロジック
│   ├── db/                    # プロジェクト DB（基本テーブル、本文、人物、用語、埋め込みテキスト、更新、グラフなどのリポジトリ）
│   ├── database.py            # db パッケージの窓口（from db import ProjectDatabase）
│   ├── translator.py          # AI 翻訳の窓口（バッチ / 単文 / 人名 / 分析）
│   ├── llm_client.py          # OpenAI 互換クライアント（再試行 / エラー分類）
│   ├── prompts.py / prompt_data.py   # プロンプトテンプレートと静的参照データ
│   ├── token_budget.py        # トークン予算の共通計算（バッチ / 文脈 / 出力上限）
│   ├── translation_service.py # 翻訳処理の制御（分割 / 文脈 / DB 保存）
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # ストーリーの静的解析（分岐 / シーン / 動的遷移の復元、実験的機能）
│   ├── scene_builder.py / scene_composer.py   # 分岐図の構築 / Pillow によるシーンサムネイルの合成
│   ├── render_sandbox.py      # Ren'Py エンジン描画用サンドボックス（特に実験的な機能）
│   ├── ai_screener.py         # 埋め込みテキストの AI 審査
│   ├── source_tree.py         # ソースツリーのキャッシュ（事前判定と詳細判定で入出力を再利用）
│   ├── embedded_strings.py    # 埋め込みテキストの抽出とマーキング
│   ├── rt_home.py             # データルートの決定
│   ├── proc_registry.py       # 子プロセス管理（終了時にプロセスツリーを一括停止して孤立を防止）
│   ├── services/              # サービス層（作成 / 更新 / 書き出し / 人名 / 埋め込み / 分岐図 / 相関図と game_pipeline の共通制御）
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # ユーザーデータ（コミット禁止）
```

#### データベースのテーブル構成

| テーブル | 説明 |
| :--- | :--- |
| `project_meta` | プロジェクトのメタデータ（キーと値） |
| `dialogues` | 会話の翻訳（所属ラベルを含む） |
| `ui_texts` | UI 文字列の翻訳 |
| `characters` | 人物情報（人名、画像、台詞数。主キーは `id`） |
| `glossary` | 用語集 |
| `embedded_candidates` | 埋め込みテキスト候補（AI の判定を保存） |
| `story_nodes` / `story_edges` | ストーリー分岐図のシーンノードと遷移エッジ（実験的機能） |
| `story_scenes` / `story_scene_edges` | シーンカード、サムネイル候補と対応関係（実験的機能） |
| `char_relations` / `char_avatars` | 人間関係と立ち絵の顔画像（実験的機能） |
| `data/app.db: jobs / job_events / settings` | タスク / イベントストリーム / グローバル設定 |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | 予約タスク / LLM 呼び出し記録 / 日別使用量 |

</details>

---

## 謝辞、ライセンス、法令遵守

本プロジェクトは **MIT ライセンス** で公開されています（[LICENSE](../../LICENSE) を参照）。以下のオープンソースプロジェクトに感謝します。

- **[Ren'Py](https://github.com/renpy/renpy)**（[公式サイト](https://www.renpy.org/)）。翻訳テンプレートの生成と書き出したゲームの実行に SDK とエンジンを使用します。主に MIT、一部 LGPL で、著作権は Tom Rothamel 氏と貢献者に帰属します。SDK は同梱されていません。必要に応じてアプリが公式サイトからダウンロードします。
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**。`.rpyc` 逆コンパイラー（MIT ライセンス、Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn）。ライセンス全文は配布物の `tools/unrpyc/LICENSE` に含まれます。
- **Python Embeddable Package**（PSF ライセンス、`tools/python-embed/LICENSE.txt`）。Windows 版のみに同梱され、凍結環境で逆コンパイル用の子プロセスに使用します。

> [!CAUTION]
> **ご利用前に必ずご確認ください**
> 1. 本ツールは**学習、研究、個人利用**専用です。正当な権利を持つか、原作者の明示的な許可を得たゲームだけを翻訳してください。権利を侵害する配布や商用利用は禁止します。
> 2. 翻訳やバージョン更新の前に元のゲームファイルをバックアップすることをおすすめします。
> 3. 本ツールを使用すると、以下の免責事項をすべて読み、同意し、法的責任および利用上の責任を負うことを了承したものとみなします。

<details>
<summary><b>📜 免責事項の全文を表示（全 9 条）</b></summary>

<br>

#### 1. ツールの目的
本ツール（Ren'Py ゲーム翻訳ツール）は**学習、研究、個人利用**専用です。利用者が**正当な権利を有する**ゲーム、または**原作者の明示的な許可を得た**ゲームの翻訳を支援します。

#### 2. 利用者の責任
本ツールの利用者は以下を守ってください。
- **現地法令の遵守**。お住まいの国や地域の法令に従って利用してください。
- **知的財産権の尊重**。正当な権利または許可があるゲームだけを翻訳してください。
- **正当な許可の取得**。ゲームの翻訳前に原作者または著作権者の明示的な許可を得てください。
- **利用責任の負担**。本ツールの利用によるあらゆる結果について、利用者が単独ですべての責任を負います。

#### 3. 法令遵守
以下に関する法令は国や地域によって異なります。
- **著作権法**。翻訳権は著作権の一部であり、無許可の翻訳は侵害となる可能性があります。
- **コンテンツ規制**。デジタルコンテンツの流通規制は国により異なります。
- **デジタル著作権**。DMCA などの法律にはデジタルコンテンツに関する特別な規定があります。
- **輸出管理**。一部のコンテンツは輸出管理法令の対象となる場合があります。

**適用される地域の法令を理解し遵守する責任は利用者にあります。**

#### 4. 開発者の免責
本ツールの開発者は以下の立場をとります。
- ゲームのコンテンツを一切**制作、保存、配布しません**。
- **いかなる権利侵害も奨励、支援しません。**
- **利用者による本ツールの使用について法的責任を負いません。**
- **本ツールの利用による直接または間接の損失について責任を負いません。**
- **いつでも本ツールを変更、更新、終了する権利を留保します。**

#### 5. 著作権表示
- Ren'Py エンジンの著作権は [Tom Rothamel](https://www.renpy.org/) に帰属します。
- 本ツールは翻訳を支援するものであり、ゲームの著作権を保有しません。
- 翻訳後のゲームの著作権は原作者に帰属します。
- 利用者は原作者の知的財産権と創作の成果を尊重してください。

#### 6. 禁止事項
本ツールを以下の目的で使用することを固く禁じます。
- 著作物の無許可翻訳
- 無許可の翻訳物の配布
- 他者の知的財産権の侵害
- 違法なコンテンツの配布
- あらゆる違法行為

#### 7. 免責条項
**本ツールは現状のまま提供され、明示・黙示を問わず保証はありません。開発者はいかなる場合も以下の責任を負いません。**
- 直接的、間接的、付随的、特別、懲罰的または結果的な損害
- 現地法令への違反に起因する結果
- 著作権侵害に起因する請求

#### 8. 使用による同意
本ツールを使用すると、以下を了承したものとみなします。
- 本免責事項の全条項を読み、理解し、同意したこと
- 現地法令で本ツールの使用が認められていることを確認したこと
- 適用されるすべての法令を遵守すること

#### 9. 準拠法
本免責事項の解釈と執行には開発者の所在地の法律が適用されます。紛争は友好的な協議で解決するものとします。

*ゲーム開発者の努力を尊重し、正規版を応援してください。現地の法令を守り、知的財産権を尊重してください。本ツールは学習と研究用です。商用利用はお控えください。*

</details>

---

## 💝 開発を支援

本ツールは無料のオープンソースです。外部モデルの利用には料金がかかる場合があります。中国語化の時間を短縮できたら、**Star** を付けるか、以下の方法で作者にコーヒーをごちそうください。ご支援は機能追加と不具合修正に活用します。

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Star をお願いします！" width="660">
</a>

<sub>🐳 応援画像は <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a> が提供しています。GitHub の Star 数に応じてクジラが成長する README 用の応援画像サービスです。ご自分のリポジトリにもどうぞ。</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Afdian で支援する"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipay の支払い用 QR コード" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat Pay の支払い用 QR コード" height="320"> |

</div>
