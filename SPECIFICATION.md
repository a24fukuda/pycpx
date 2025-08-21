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

- 関数スコープ行数（関数/メソッド）: 200
- クラススコープ行数（クラス）: 1000
- モジュールスコープ行数（モジュール）: 5000
- サイクロマティック複雑度（関数/メソッド）: 10（ネスト深度を含む）
- 認知的複雑度（関数/メソッド）: 15
- 引数複雑度（関数/メソッド）: 6
- 命名複雑度（関数/メソッド）: 4

CLI 引数または設定ファイルで上書きできます。`null` を設定すると該当ルールを無効化します。

### CLI オプション（追加）

- `--config PATH` : 設定ファイルのパス（省略時はカレントの `.pycpx.json` があれば読む）
- `--max-function-scope N` : 関数スコープ行数の上書き
- `--max-class-scope N` : クラススコープ行数の上書き
- `--max-module-scope N` : モジュールスコープ行数の上書き
- `--max-cyclomatic-complexity N` : サイクロマティック複雑度の上書き
- `--max-cognitive-complexity N` : 認知的複雑度の上書き
- `--max-argument-complexity N` : 引数複雑度の上書き
- `--max-naming-complexity N` : 命名複雑度の上書き
- `--exclude-dir NAME` : 除外ディレクトリ（複数可、設定ファイルとマージ）
- `--include-hidden` : 隠しディレクトリを含める（設定ファイルとマージ）

### 設定ファイル（`.pycpx.json`）

```json
{
  "thresholds": {
    "max_function_scope": 200,
    "max_class_scope": 1000,
    "max_module_scope": 5000,
    "max_cyclomatic_complexity": 10,
    "max_cognitive_complexity": 15,
    "max_argument_complexity": 6,
    "max_naming_complexity": 4
  },
  "exclude": [".git", "dist", "build", "venv", ".venv"],
  "include": ["src", "app"],
  "include_hidden": false
}
```

**注意**: `exclude_dirs` は後方互換性のため引き続きサポートされますが、新しい `exclude` フィールドの使用を推奨します。

CLI 引数は設定ファイルの値を上書きします。

### 代替設定ファイル（`pyproject.toml`）

`pyproject.toml` の `[tool.pycpx]` セクションでも設定できます（`.pycpx.json` が無い場合に自動検出）。

```toml
[tool.pycpx]
include_hidden = false
exclude = [".git", "dist", "build", ".venv", "venv"]
include = ["src", "app"]  # オプション: 対象ディレクトリを限定

[tool.pycpx.thresholds]
max_function_scope = 200
max_class_scope = 1000
max_module_scope = 5000
max_cyclomatic_complexity = 10
max_cognitive_complexity = 15
max_argument_complexity = 6
max_naming_complexity = 4
```

備考: Python 3.11 以上では標準の `tomllib` で読み込みます。3.11 未満では `pyproject.toml` は自動検出されません（`.pycpx.json` をご利用ください）。

#### 設定スキーマ（型と既定値）

- `thresholds` (object)
  - `max_function_scope` (integer | null, default: 200)
  - `max_class_scope` (integer | null, default: 1000)
  - `max_module_scope` (integer | null, default: 5000)
  - `max_cyclomatic_complexity` (integer | null, default: 10)
  - `max_cognitive_complexity` (integer | null, default: 15)
  - `max_argument_complexity` (integer | null, default: 6)
  - `max_naming_complexity` (integer | null, default: 4)
  - 備考: `null` を指定すると該当ルールを無効化。
- `exclude_dirs` (string[]) **[非推奨]**
  - 後方互換性のため引き続きサポート。新規では `exclude` を使用。
- `exclude` (string[])
  - 例: `[".git", "dist", "build", ".venv", "venv"]`
  - 既定: ツール内のデフォルトに加え、ここで指定した値を使用。
- `include` (string[]) **[オプション]**
  - 例: `["src", "app"]`
  - 指定した場合、これらのディレクトリ内のファイルのみを解析対象とする。
  - 未指定の場合は全ディレクトリが対象（exclude で除外されるものを除く）。
- `include_hidden` (boolean, default: false)

#### 優先順位とマージ規則

- 読み込み順: `--config PATH` 指定があればそのファイル、無ければカレントの `.pycpx.json` → `pyproject.toml` の順で探す。
- CLI は設定ファイルを上書き（しきい値）。
- 除外ディレクトリはマージ（設定ファイルの `exclude`（または `exclude_dirs`）に `--exclude-dir` で追加）。
- `exclude` フィールドは `exclude_dirs` より優先される（両方指定された場合）。
- `include_hidden` は論理和（設定ファイルか CLI のどちらかが true なら有効）。

### 違反出力

- 表形式: テーブル出力の末尾に「Violations」テーブルを表示（違反がある場合）。
- JSON: ルートに `violations` 配列を含める。
  - 形式: `{ id, title, message, location { path, start, end }, subject { qualname, kind }, metrics { ... }, threshold }`
  - ルール ID: `PCX002`(MaxFunctionScopeLines), `PCX013`(MaxClassScopeLines), `PCX014`(MaxModuleScopeLines), `CCX001`(CyclomaticComplexity), `COG001`(CognitiveComplexity), `ARG001`(ArgumentComplexity), `NAM001`(NamingComplexity)

### 終了コード

- 違反が 1 件以上あれば非 0（2）で終了。違反が無ければ 0。

---

## 測定指標

### モジュール単位

- 総行数
- クラス数
- トップレベル関数数
- メソッド数（クラス直下の関数）
- 最大スコープ行数（モジュール内の最大クラス/関数/メソッド）

### クラス単位

- 開始行・終了行
- スコープ行数（クラス全体の行数）
- メソッド数
- メソッド詳細（オプション）

### メソッド/関数単位

- 修飾名（`ClassName.method` 形式）
- 開始行・終了行
- スコープ行数（関数本体の行数）
- サイクロマティック複雑度（McCabe の公式による、ネスト深度を含む）
- 認知的複雑度（SonarSource の定義による）
- 引数複雑度（引数の数・種類・デフォルト値による）
- 命名複雑度（関数名・変数名の複雑さによる）

---

## 複雑度指標の定義

### サイクロマティック複雑度（関数/メソッド）

McCabe の公式に基づく複雑度指標：

- 基本値: 1（関数自体）
- 判定ノード: `if`, `elif`, `while`, `for`/`async for`, `try` の `except`/`except*`, `match` の `case`, 条件式 `IfExp`, 三項演算子, 短絡評価の `and`/`or` に対して +1
- 内包表記の条件: リスト内包・辞書内包・集合内包・ジェネレータ式内の `if` 条件に対して +1
- 計算式: 判定ノード数 + 1

### 認知的複雑度（関数/メソッド）

SonarSource の定義に基づくネスト重み付き複雑度指標：

- 基本構造（ネストレベル 0）: `if`, `elif`, `while`, `for`/`async for`, `try` の `except`/`except*`, `match` の `case`, 条件式 `IfExp`, 三項演算子, 短絡評価の `and`/`or`, 内包表記条件 に対して +1
- ネスト加重: 各構造がネストレベル n にある場合、基本値に加えて +n
- ネストレベル計算: 関数・クラス定義、`else`/`elif`/`finally` は除外し、制御構造のみを計算対象とする

### 引数複雑度（関数/メソッド）

関数の引数による複雑度指標：

- 基本引数数: 位置引数・キーワード専用引数・位置専用引数の合計
- デフォルト値: デフォルト値を持つ引数ごとに +1
- 可変引数: `*args`があれば +1、`**kwargs`があれば +1

### 命名複雑度（関数/メソッド）

命名の複雑さを測る指標：

- 関数名: 3 文字未満で +2、25 文字超で +1、アンダースコア数分を加算
- 変数名: 関数内で 2 文字以下の変数名 3 個ごとに +1、20 文字超の変数名ごとに +1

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

### 実行方法

PyCpx は以下の方法で実行できます：

1. **コマンドラインツールとして** (推奨)

   ```bash
   pycpx .
   pycpx src/ --json
   ```

2. **Python モジュールとして**
   ```bash
   python -m pycpx .
   python -m pycpx src/ --by-method
   ```

### 出力例（モジュール単位）

```text
Module            | Lines | Classes | Functions | Methods | MaxScopeLines
------------------+-------+---------+-----------+---------+---------------
src/example.py    |   123 |       2 |         1 |       5 |            45
```

### 出力例（クラス単位）

```text
Module          | Class   | LineStart | LineEnd | ScopeLines | Methods
----------------+---------+-----------+---------+------------+--------
src/example.py  | Parser  |         5 |      50 |         46 |      3
```

### 出力例（メソッド単位）

```text
Module          | QualName         | LineStart | LineEnd | ScopeLines | CyclomaticCC | CognitiveCC | ArgComplexity | NamingComplexity
----------------+------------------+-----------+---------+------------+--------------+-------------+---------------+------------------
src/example.py  | Parser.parse     |        10 |      30 |         21 |           4  |          7  |             3 |                2
```

---

## 型安全性

PyCpx は内部的に StrEnum を使用して型安全性を確保しています：

- **SubjectKind**: `"method"`, `"function"`, `"class"`, `"module"`
- **ViolationId**: `"PCX002"`, `"PCX013"`, `"PCX014"`, `"CCX001"`, `"COG001"`, `"ARG001"`, `"NAM001"`

これにより、JSON 出力の一貫性と型チェックの精度が向上しています。

---

## 除外対象

以下のディレクトリはデフォルトで無視される：

- .git, .hg, .svn
- **pycache**
- site-packages
- dist, build
- .venv, venv
- .mypy_cache, .pytest_cache
