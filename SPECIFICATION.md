# PyCpx — Python Code Complexity Analyzer

## 概要

**PyCpx** は Python ソースコードの「複雑さ」を解析する CLI ツールです。  
モジュール単位だけでなく、クラス別・メソッド/関数別に行数・ネストの深さ・スコープの大きさなどを計測し、コードの構造的な複雑さを可視化します。

---

## 要件

- **対象言語**: Python 3.8 以降
- **入力**: Python ファイル単体またはディレクトリ（再帰的に `.py` を探索）
- **出力形式**:
  - テーブル（標準出力、モジュール/クラス/メソッドごと）
  - JSON（`--json` オプション、詳細付き `--details`）

---

## 解析 + 規約チェック（違反検出）

本ツールは解析と違反チェックを常にセットで実行します（専用の `--lint` モードは無し）。

### しきい値（デフォルト値）

- 最大ネスト深さ（関数/メソッド）: 4
- スコープ行数（関数/メソッド）: 200
- 最大ブロック行数（if/for/while/try/match 等）: 80

CLI 引数または設定ファイルで上書きできます。`null` を設定すると該当ルールを無効化します。

### CLI オプション（追加）

- `--config PATH` : 設定ファイルのパス（省略時はカレントの `.pycpx.json` があれば読む）
- `--max-nesting N` : 最大ネスト深さの上書き
- `--max-scope N` : スコープ行数の上書き
- `--max-inner N` : 最大ブロック行数の上書き
- `--exclude-dir NAME` : 除外ディレクトリ（複数可、設定ファイルとマージ）
- `--include-hidden` : 隠しディレクトリを含める（設定ファイルとマージ）

### 設定ファイル（`.pycpx.json`）

```json
{
  "thresholds": {"max_nesting": 4, "max_scope": 200, "max_inner": 80},
  "exclude_dirs": [".git", "dist", "build", "venv", ".venv"],
  "include_hidden": false
}
```

CLI 引数は設定ファイルの値を上書きします。

#### 設定スキーマ（型と既定値）

- `thresholds` (object)
  - `max_nesting` (integer | null, default: 4)
  - `max_scope` (integer | null, default: 200)
  - `max_inner` (integer | null, default: 80)
  - 備考: `null` を指定すると該当ルールを無効化。
- `exclude_dirs` (string[])
  - 例: `[".git", "dist", "build", ".venv", "venv"]`
  - 既定: ツール内のデフォルトに加え、ここで指定した値を使用。
- `include_hidden` (boolean, default: false)

#### 優先順位とマージ規則

- 読み込み順: `--config PATH` 指定があればそのファイル、無ければカレントの `.pycpx.json` を探す。
- CLI は設定ファイルを上書き（しきい値）。
- 除外ディレクトリはマージ（設定ファイルの `exclude_dirs` に `--exclude-dir` で追加）。
- `include_hidden` は論理和（設定ファイルか CLI のどちらかが true なら有効）。

### 違反出力

- 表形式: テーブル出力の末尾に「Violations」テーブルを表示（違反がある場合）。
- JSON: ルートに `violations` 配列を含める。
  - 形式: `{ id, title, message, location { path, start, end }, subject { qualname, kind }, metrics { ... }, threshold }`
  - ルールID: `PCX001`(MaxNesting), `PCX002`(MaxScopeLines), `PCX003`(MaxInnerBlock)

### 終了コード

- 違反が 1 件以上あれば非 0（2）で終了。違反が無ければ 0。

---

## 測定指標

### モジュール単位

- 総行数
- クラス数
- トップレベル関数数
- メソッド数（クラス直下の関数）
- 最大ネスト深さ（全関数/メソッド/トップレベルを対象）
- 最大スコープ行数（モジュール内の最大クラス/関数/メソッド）
- 複雑度合計（サイクロマティック、コグニティブの合計値）

### クラス単位

- 開始行・終了行
- スコープ行数（クラス全体の行数）
- メソッド数
- 複雑度合計（クラス配下メソッドのサイクロマティック、コグニティブの合計）
- メソッド詳細（オプション）

### メソッド/関数単位

- 修飾名（`ClassName.method` 形式）
- 開始行・終了行
- スコープ行数（関数本体の行数）
- 最大ネスト深さ
- 最大ブロック行数（if/for/while/try など単一ブロックの最大行数）
- サイクロマティック複雑度（Cyclomatic Complexity）
- コグニティブ複雑度（Cognitive Complexity）

---

## 複雑度の定義

### サイクロマティック複雑度（Cyclomatic Complexity）
- 関数/メソッドごとに `1 + 決定点の数` として算出。
- 決定点に含める構文: `if/elif`, `for/async for`, `while`, `try` の `except` ハンドラ, 条件演算子（`a if cond else b`）, 論理演算（`and`/`or` はオペランド間の結合回数）。
- 内包表記は `if` 条件の数を加算。

### コグニティブ複雑度（Cognitive Complexity）
- 関数/メソッドごとに「読み解きにくさ」を近似して算出。
- 加点ルール（簡易版）:
  - `if/for/while/try/except` を 1 加点し、入れ子の深さ分を追加加点（`1 + nesting`）。
  - `elif` はチェーンとして 1 加点（入れ子加点なし）。
  - `try` の各 `except` は 1 + nesting を加点。
  - `else`/`finally`/`orelse` のブロックは加点せず集計のみ（本体は再帰走査）。
  - 論理演算や内包表記などの式レベル要素は現状オプション（実装は段階的）。

注: 実装はPython ASTに基づく近似であり、Sonar等の定義と完全一致を保証しません。

---

## ネスト深さの定義

- `if` / `for` / `while` / `with` / `try` / `match` などのブロック導入文を **+1 段階**としてカウント。
- `def` / `class` 自体はネストに含めないが、その内部は解析対象。
- 再帰的に子ブロックを探索し、最大深さを計算。

---

## 動作仕様

### コマンドライン引数

- `path` : 解析対象（ファイルまたはディレクトリ、デフォルトは `.`）
- `--json` : JSON 出力
- `--details` : JSON にクラス/メソッド詳細を含める
- `--by-class` : クラス単位のテーブルを出力
- `--by-method` : メソッド/関数単位のテーブルを出力
- `--include-hidden` : 隠しディレクトリを含める
- `--exclude-dir NAME` : 除外するディレクトリを指定（複数指定可能）
- `--version` : バージョン表示（例: `PyCpx 1.0.0`）

### 出力例（モジュール単位）

```text
Module            | Lines | Classes | Functions | Methods | MaxNest | MaxScopeLines | CycloSum | CognSum
------------------+-------+---------+-----------+---------+---------+---------------+----------+---------
src/example.py    |   123 |       2 |         1 |       5 |       4 |            45 |       32 |      29
```

### 出力例（クラス単位）

```text
Module          | Class   | LineStart | LineEnd | ScopeLines | Methods | CycloSum | CognSum
----------------+---------+-----------+---------+------------+--------+----------+---------
src/example.py  | Parser  |         5 |      50 |         46 |      3 |       14 |      12
```

### 出力例（メソッド単位）

```text
Module          | QualName         | LineStart | LineEnd | ScopeLines | MaxNest | MaxInnerBlock | Cyclo | Cogn
----------------+------------------+-----------+---------+------------+---------+---------------+-------+-----
src/example.py  | Parser.parse     |        10 |      30 |         21 |       3 |            12 |     6 |   5
```

---

## 除外対象

以下のディレクトリはデフォルトで無視される：

- .git, .hg, .svn
- **pycache**
- site-packages
- dist, build
- .venv, venv
- .mypy_cache, .pytest_cache
