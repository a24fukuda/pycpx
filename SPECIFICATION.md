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
- 条件分岐数（関数/メソッド）: 8
- 最大論理演算子数（関数/メソッド）: 2
- ブロック数（関数/メソッド）: 12
- クラス合計（BranchSum/BlockSum）: 30 / 40、クラス最大Bool演算子数: 3
- モジュール合計（BranchSum/BlockSum）: 120 / 200、モジュール最大Bool演算子数: 3

CLI 引数または設定ファイルで上書きできます。`null` を設定すると該当ルールを無効化します。

### CLI オプション（追加）

- `--config PATH` : 設定ファイルのパス（省略時はカレントの `.pycpx.json` があれば読む）
- `--max-nesting N` : 最大ネスト深さの上書き
- `--max-scope N` : スコープ行数の上書き
- `--max-inner N` : 最大ブロック行数の上書き
- `--max-branches N` : 条件分岐数の上書き
- `--max-bool-ops N` : 一つの論理式に含まれる論理演算子数（最大）の上書き
- `--max-blocks N` : ブロック数の上書き
- `--max-class-branches N` / `--max-class-bool-ops N` / `--max-class-blocks N`
- `--max-module-branches N` / `--max-module-bool-ops N` / `--max-module-blocks N`
- `--exclude-dir NAME` : 除外ディレクトリ（複数可、設定ファイルとマージ）
- `--include-hidden` : 隠しディレクトリを含める（設定ファイルとマージ）

### 設定ファイル（`.pycpx.json`）

```json
{
  "thresholds": {
    "max_nesting": 4,
    "max_scope": 200,
    "max_inner": 80,
    "max_branches": 8,
    "max_bool_ops": 2,
    "max_blocks": 12,
    "max_class_branches_sum": 30,
    "max_class_bool_ops_max": 3,
    "max_class_blocks_sum": 40,
    "max_module_branches_sum": 120,
    "max_module_bool_ops_max": 3,
    "max_module_blocks_sum": 200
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
max_nesting = 4
max_scope = 200
max_inner = 80
max_branches = 8
max_bool_ops = 2
max_blocks = 12
max_class_branches_sum = 30
max_class_bool_ops_max = 3
max_class_blocks_sum = 40
max_module_branches_sum = 120
max_module_bool_ops_max = 3
max_module_blocks_sum = 200
```

備考: Python 3.11 以上では標準の `tomllib` で読み込みます。3.11 未満では `pyproject.toml` は自動検出されません（`.pycpx.json` をご利用ください）。

#### 設定スキーマ（型と既定値）

- `thresholds` (object)
  - `max_nesting` (integer | null, default: 4)
  - `max_scope` (integer | null, default: 200)
  - `max_inner` (integer | null, default: 80)
  - `max_branches` (integer | null, default: 8)
  - `max_bool_ops` (integer | null, default: 2)
  - `max_blocks` (integer | null, default: 12)
  - `max_class_branches_sum` (integer | null, default: 30)
  - `max_class_bool_ops_max` (integer | null, default: 3)
  - `max_class_blocks_sum` (integer | null, default: 40)
  - `max_module_branches_sum` (integer | null, default: 120)
  - `max_module_bool_ops_max` (integer | null, default: 3)
  - `max_module_blocks_sum` (integer | null, default: 200)
  - **`max_cyclomatic_complexity` (integer | null, default: 10)**
  - **`max_cognitive_complexity` (integer | null, default: 15)**
  - 備考: `null` を指定すると該当ルールを無効化。
- `exclude_dirs` (string[]) **[非推奨]**
  - 後方互換性のため引き続きサポート。新規では `exclude` を使用。
- `exclude` (string[])
  - 例: `[".git", "dist", "build", ".venv", "venv"]`
  - 既定: ツール内のデフォルトに加え、ここで指定した値を使用。
- `include` (string[]) **[オプション]**
  - 例: `["src", "app"]`
  - 指定した場合、これらのディレクトリ内のファイルのみを解析対象とする。
  - 未指定の場合は全ディレクトリが対象（excludeで除外されるものを除く）。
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
  - ルールID: `PCX001`(MaxNesting), `PCX002`(MaxScopeLines), `PCX003`(MaxInnerBlock), `PCX004`(MaxBranches), `PCX005`(MaxBoolOps), `PCX006`(MaxBlocks), `PCX007`(ClassBranchSum), `PCX008`(ClassMaxBoolOps), `PCX009`(ClassBlockSum), `PCX010`(ModuleBranchSum), `PCX011`(ModuleMaxBoolOps), `PCX012`(ModuleBlockSum), `CCX001`(CyclomaticComplexity), `COG001`(CognitiveComplexity)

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
- 条件分岐合計（関数/メソッド内の条件分岐数の合計）
- 最大論理演算子数（モジュール内の単一の論理式に含まれる論理演算子の最大数）
- ブロック合計（`if/for/while/with/try/match` などブロック導入文の出現回数の合計）

### クラス単位

- 開始行・終了行
- スコープ行数（クラス全体の行数）
- メソッド数
- 条件分岐合計（配下メソッドの条件分岐数の合計）
- 最大論理演算子数（配下メソッドの論理式における最大値）
- ブロック合計（配下メソッドにおけるブロック導入文の合計）
- メソッド詳細（オプション）

### メソッド/関数単位

- 修飾名（`ClassName.method` 形式）
- 開始行・終了行
- スコープ行数（関数本体の行数）
- 最大ネスト深さ
- 最大ブロック行数（if/for/while/try など単一ブロックの最大行数）
- 条件分岐数（`if`/`elif`/条件式`a if cond else b`、`match`の`case`の合計）
- 最大論理演算子数（単一の論理式に含まれる`and`/`or`の演算子数、オペランド数-1の最大）
- ブロック数（`if/for/async for/while/with/async with/try/match` の出現回数。入れ子は親子とも加算）

---

## 条件分岐・論理演算子の定義

### 条件分岐数（関数/メソッド）
- 対象: `if`（1 加算）と同一チェーンの `elif`（各 1 加算）、条件式 `IfExp`（1 加算）、`match` の `case`（ケース数を加算）。`else` は加算しない。

### 最大論理演算子数（関数/メソッド）
- 対象: `BoolOp` の `and`/`or`。オペランド数が `n` のとき論理演算子は `n-1`。関数内の全 `BoolOp` についてこの値の最大を記録。

### ブロック数（関数/メソッド）
- 対象: `if`, `for`/`async for`, `while`, `with`/`async with`, `try`, `match`。
- `elif` は `if` の連鎖として独立の `if` ノードとして数えられるため、各 `elif` も 1 として加算。`else`/`finally` は加算しない。

### サイクロマティック複雑度（関数/メソッド）
McCabeの公式に基づく複雑度指標：
- 基本値: 1（関数自体）
- 判定ノード: `if`, `elif`, `while`, `for`/`async for`, `try` の `except`/`except*`, `match` の `case`, 条件式 `IfExp`, 三項演算子, 短絡評価の `and`/`or` に対して +1
- 内包表記の条件: リスト内包・辞書内包・集合内包・ジェネレータ式内の `if` 条件に対して +1
- 計算式: 判定ノード数 + 1

### 認知的複雑度（関数/メソッド）
SonarSourceの定義に基づくネスト重み付き複雑度指標：
- 基本構造（ネストレベル 0）: `if`, `elif`, `while`, `for`/`async for`, `try` の `except`/`except*`, `match` の `case`, 条件式 `IfExp`, 三項演算子, 短絡評価の `and`/`or`, 内包表記条件 に対して +1
- ネスト加重: 各構造がネストレベル n にある場合、基本値に加えて +n
- ネストレベル計算: 関数・クラス定義、`else`/`elif`/`finally` は除外し、制御構造のみを計算対象とする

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

### 実行方法

PyCpxは以下の方法で実行できます：

1. **コマンドラインツールとして** (推奨)
   ```bash
   pycpx .
   pycpx src/ --json
   ```

2. **Pythonモジュールとして**
   ```bash
   python -m pycpx .
   python -m pycpx src/ --by-method
   ```

### 出力例（モジュール単位）

```text
Module            | Lines | Classes | Functions | Methods | MaxNest | MaxScopeLines | BranchSum | MaxBoolOps | BlockSum
------------------+-------+---------+-----------+---------+---------+---------------+-----------+-----------+---------
src/example.py    |   123 |       2 |         1 |       5 |       4 |            45 |        18 |         3 |      27
```

### 出力例（クラス単位）

```text
Module          | Class   | LineStart | LineEnd | ScopeLines | Methods | BranchSum | MaxBoolOps | BlockSum
----------------+---------+-----------+---------+------------+--------+-----------+-----------+---------
src/example.py  | Parser  |         5 |      50 |         46 |      3 |         9 |         2 |      12
```

### 出力例（メソッド単位）

```text
Module          | QualName         | LineStart | LineEnd | ScopeLines | MaxNest | MaxInnerBlock | CondBranches | MaxBoolOps | Blocks
----------------+------------------+-----------+---------+------------+---------+---------------+--------------+-----------+-------
src/example.py  | Parser.parse     |        10 |      30 |         21 |       3 |            12 |            4 |         2 |     7
```

---

## 型安全性

PyCpxは内部的にStrEnumを使用して型安全性を確保しています：

- **SubjectKind**: `"method"`, `"function"`, `"class"`, `"module"`
- **ViolationId**: `"PCX001"` から `"PCX012"` までの違反ID

これにより、JSON出力の一貫性と型チェックの精度が向上しています。

---

## 除外対象

以下のディレクトリはデフォルトで無視される：

- .git, .hg, .svn
- **pycache**
- site-packages
- dist, build
- .venv, venv
- .mypy_cache, .pytest_cache
