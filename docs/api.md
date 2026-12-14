# MHWildsCraftBook API設計書

「回復薬」を探すときは、一覧から番号と名前を取得する。002「回復薬グレート」を開いたら必要な素材と入手先を取得し、素材の「回復薬」から001の作り方へ進める。各画面がどの情報をいつ取得し、何をまとめて保存するかを定める。

[初版の21機能](requirements.md#2-機能要件)と[7種類の画面](ui-ux.md#3-画面構成と画面遷移)に対応する実装前の設計である。例のアイテムID、版、入手先は説明用の値とし、[初期レシピの番号](requirements.md#31-初期データ)と区別する。各例は続きと明記したもの以外、独立している。

[操作一覧](#1-操作一覧) ・ [共通形式](#2-共通形式) ・ [ログイン](#3-ログインとログアウト) ・ [入力候補](#4-カテゴリと入力候補) ・ [検索と詳細](#5-レシピの検索と詳細) ・ [レシピ保存](#6-レシピの登録と編集) ・ [星と削除](#7-お気に入りとレシピ削除) ・ [素材](#8-素材の検索と管理) ・ [入手先](#9-入手先の管理) ・ [エラー](#10-エラー応答)

## 1. 操作一覧

全18操作のパスの先頭に `/api/v1` を付ける。例えばレシピ一覧の取得先は `/api/v1/recipes` となる。表と本文ではこの共通部分を省略する。

未認証で利用できるのは **01のログインのみ**。ログインを含む変更要求では、まず[送信元の確認](common-security.md#3-変更要求の保護)を行う。02〜18は、起動時のログイン状態確認も含めて、有効なセッションがなければ401を返す。「画面と操作」から該当する入出力例に移動できる。

| No. | メソッド | パス | 画面と操作 | 機能 | 成功 | 主なテーブル |
| --- | --- | --- | --- | --- | --- | --- |
| 01 | POST | `/session` | [ログイン画面で本人確認](#3-ログインとログアウト) | F-19 | 201 | users、sessions |
| 02 | GET | `/session` | [起動・再表示時にログイン状態を確認](#3-ログインとログアウト) | F-19、F-21 | 200 | sessions |
| 03 | DELETE | `/session` | [共通ヘッダーからログアウト](#3-ログインとログアウト) | F-20 | 204 | sessions |
| 04 | GET | `/categories` | [レシピ一覧と登録・編集でカテゴリを選択](#4-カテゴリと入力候補) | F-02、F-04、F-08 | 200 | categories |
| 05 | GET | `/items` | [レシピ登録・編集で完成品・必要素材を選択](#4-カテゴリと入力候補) | F-02、F-04、F-14 | 200 | items、products、materials、recipes |
| 06 | GET | `/recipes` | [レシピ一覧で検索・絞り込み・並べ替え・マイリスト表示](#5-レシピの検索と詳細) | F-01、F-06、F-07、F-08、F-09、F-12、F-21 | 200 | recipes、products、items、recipe_ingredients |
| 07 | POST | `/recipes` | [レシピ登録で新規素材もまとめて保存](#6-レシピの登録と編集) | F-02、F-14 | 201 | recipes、products、items、materials、recipe_ingredients |
| 08 | GET | `/recipes/{id}` | [レシピ詳細を表示し、編集や削除の影響を確認](#5-レシピの検索と詳細) | F-03、F-04、F-05、F-18、F-21 | 200 | recipes、products、items、materials、recipe_ingredients、material_sources |
| 09 | PATCH | `/recipes/{id}` | [レシピ編集で内容変更・改名・付け替え](#6-レシピの登録と編集) | F-04、F-14、F-21 | 200 | recipes、products、items、materials、recipe_ingredients |
| 10 | DELETE | `/recipes/{id}` | [削除確認ダイアログで確定](#7-お気に入りとレシピ削除) | F-05、F-21 | 204 | recipes、recipe_ingredients、products、items、materials |
| 11 | PUT | `/recipes/{id}/favorite` | [レシピ一覧・詳細で星を付け外し](#7-お気に入りとレシピ削除) | F-10、F-11、F-12、F-21 | 200 | recipes |
| 12 | GET | `/materials` | [素材一覧の表示・レシピ一覧での素材選択](#8-素材の検索と管理) | F-07、F-13、F-21 | 200 | materials、items、material_sources、recipes |
| 13 | GET | `/materials/{id}` | [素材詳細・編集で入手先、作り方、使用状況を確認](#8-素材の検索と管理) | F-15、F-16、F-17、F-18、F-21 | 200 | materials、items、material_sources、recipes、recipe_ingredients |
| 14 | PATCH | `/materials/{id}` | [素材詳細・編集で改名](#8-素材の検索と管理) | F-15、F-21 | 200 | materials、items |
| 15 | DELETE | `/materials/{id}` | [素材詳細・編集で未使用の素材を削除](#8-素材の検索と管理) | F-16、F-21 | 204 | materials、items、material_sources、recipe_ingredients、products |
| 16 | POST | `/materials/{id}/sources` | [素材詳細・編集で入手先を追加](#9-入手先の管理) | F-17、F-21 | 201 | materials、items、material_sources |
| 17 | PUT | `/materials/{id}/sources/{sourceId}` | [素材詳細・編集で入手先を1件変更](#9-入手先の管理) | F-15、F-17、F-21 | 200 | materials、items、material_sources |
| 18 | DELETE | `/materials/{id}/sources/{sourceId}` | [素材詳細・編集で入手先を1件削除](#9-入手先の管理) | F-17、F-21 | 204 | materials、items、material_sources |

F-21は両端末が同じ図鑑を再取得することで実現する。端末専用の同期APIは設けない。表のテーブルは[DB設計の9テーブル](database.md#3-テーブル定義)のうち、各操作で主に扱うものを示す。共通の本人確認は省略した。

## 2. 共通形式

### リクエストと応答

- 同一オリジンのHTTPSで通信する。本文はUTF-8のJSONで、キーはcamelCaseに統一する。POST・PUT・PATCHは `Content-Type: application/json`、GET・DELETEは本文なし。変更時は `X-Requested-With: MHWildsCraftBook` を付ける。
- パスの `{id}` はレシピなら `recipes.id`、素材なら `materials.item_id`。`{sourceId}` は `material_sources.id`。すべて必須。パス・クエリの整数は10進表記を使う。検索語 `q` は前後の空白を取り、送信時にURLエンコードする。
- 取得・変更成功は200、作成成功は201。削除成功は204で本文を返さない。応答には `X-Request-ID` と `Cache-Control: no-store` を付ける。失敗時の共通形式と画面の動作は[10章](#10-エラー応答)を参照する。
- 記載のないクエリや入力項目、同じキーの重複、型の違い、壊れたJSONは400。形式が正しい入力の必須漏れ・範囲外は422。該当の記載がなければクエリは不要。成功時のJSONは各例の全キーを返し、未設定の任意値は `null`、0件の配列は `[]` とする。
- PATCHでは省略した項目を維持する。任意の文字列は前後の空白を取り、空欄または `null` で消せる。ログイン情報は加工しない。入力上限は[DBの型](database.md#2-テーブル定義の読み方)に合わせる。

| 種類 | JSONの型と条件 |
| --- | --- |
| ID・版番号・完成個数・必要個数 | 整数 1〜4,294,967,295。数値を引用符で囲まない。レシピ番号の最低3桁への整形は表示時のみ |
| カテゴリID | 整数 1〜5。カテゴリ名は04の結果から表示 |
| 名前 | 文字列。前後の空白を除いて1〜100文字。かなや全角・半角を変換しない |
| 効果・説明、メモ、入手方法 | 文字列または `null`。各項目はUTF-8で最大65,535バイト |
| 件数・状態 | 件数は0以上の整数、状態は真偽値。日時はUTCで末尾に `Z` を付けたRFC 3339形式の文字列 |
| 一覧 | 初版はページ分割せず、`items` に条件に合う全件を返す。表示件数は配列の長さから求める |

### 保存時の版番号

`recipeVersion` は `recipes.version`、`itemVersion` は `items.version` を表す。レシピに対して**現在の完成品**の版を送るときは `productVersion` と呼び、取得元は詳細の `product.itemVersion` とする。付け替え先や必要素材の `itemVersion` と混同しない。

| 操作 | 必要な版と送信箇所 |
| --- | --- |
| レシピ登録 | 既存の完成品・素材を選ぶたびに、その `itemId` と `itemVersion` を本文に含める。新規の名前には版を付けない |
| 編集 | 本文に `recipeVersion`。完成品情報・配合の変更、付け替えでは `productVersion` も必須。選択する既存アイテムは登録時と同じ |
| 星の設定 | 一覧または詳細の `recipeVersion` を本文に含める |
| レシピ削除 | 詳細の `recipeVersion` と `productVersion` をクエリで送る |
| 素材・入手先の変更 | 親素材の `itemVersion` を送る。削除はクエリ、ほかは本文に含める |

保存は[同一トランザクションでの版照合](common-security.md#5-保存と同時編集)を経て確定する。古い版なら409、対象が既に削除されていれば404。成功時は返された版を反映し、変更が及ぶ一覧と詳細を再取得する。

## 3. ログインとログアウト

**01　POST `/session`** — `loginId`（文字列、1〜64文字）と `password`（空でない文字列）が必須。以下の山括弧内は入力欄を表す仮記号である。

```json
{
  "loginId": "<ログインID>",
  "password": "<パスワード>"
}
```

成功時は201とともにCookieを設定する。**02　GET `/session`** は200で同じ形式を返す。`expiresAt` は発行時から30日後の有効期限で、確認しても延びない。例は2026年12月14日午前0時（UTC）に発行した場合。

```json
{
  "expiresAt": "2027-01-13T00:00:00Z"
}
```

照合失敗は401 `INVALID_CREDENTIALS`、[受付制限](common-security.md#ログインの受付制限)中は429、ログイン状態が無効な場合は401 `SESSION_REQUIRED`。セッションID、パスワード、各ハッシュはJSONで返さない。

**03　DELETE `/session`** — このCookieに対応するセッションだけを無効にしてCookieを消去し、204を返す。既に無効なら401で、画面はログアウト済みとして扱う。[期限切れと明示的なログアウト](common-security.md#4-期限切れとログアウト)では入力の扱いが異なる。

## 4. カテゴリと入力候補

**04　GET `/categories`** — `categoryId`（整数）と `name`（文字列）の固定5件をID順に返す。全カテゴリを選択したときは検索条件から `categoryId` を省く。

```json
{
  "items": [
    {"categoryId": 1, "name": "回復"},
    {"categoryId": 2, "name": "補助"},
    {"categoryId": 3, "name": "罠"},
    {"categoryId": 4, "name": "調合素材"},
    {"categoryId": 5, "name": "その他"}
  ]
}
```

**05　GET `/items?q=回復薬`** — 登録・編集用の候補。任意の `q` は名前の部分一致で、未指定・空欄は全件。完成品と素材を兼ねる場合も1件にまとめ、`itemId` の昇順で返す。

```json
{
  "items": [
    {"itemId": 2, "itemVersion": 1, "name": "回復薬", "isMaterial": true, "recipeCount": 1, "categoryId": 1, "description": "体力を回復する"},
    {"itemId": 18, "itemVersion": 1, "name": "回復薬グレート", "isMaterial": false, "recipeCount": 1, "categoryId": 1, "description": "体力を大きく回復する"}
  ]
}
```

以降、この1件分を**アイテム情報**と呼ぶ。`isMaterial` は素材登録の有無、`recipeCount` はそのアイテムを作る作り方の件数。素材のみなら件数は0で `categoryId` と `description` は `null` になる。

入力した名前と完全に一致する候補があれば、IDと版を使う。作り方があるときはカテゴリと効果・説明を読み込み「別の作り方を追加」と表示する。候補の照会だけでデータは増えない。レシピ一覧で素材を絞り込むときは[12の素材一覧](#8-素材の検索と管理)を使う。

## 5. レシピの検索と詳細

### 06　GET /recipes

レシピ一覧とマイリストは同じ検索を使う。以下のクエリはすべて任意で、指定条件をANDで組み合わせる。

| キー | 型・指定値 | 省略時と検索方法 |
| --- | --- | --- |
| `q` | 文字列 | 空欄。完成品名に含まれる文字列で絞る |
| `materialId` | 素材のアイテムID | 全素材。指定時はその素材を直接使うレシピだけを返す |
| `categoryId` | カテゴリID | 全カテゴリ |
| `favoritesOnly` | `true` または `false` | `false`。`true` で星付きだけに絞る |
| `sort` | `number` または `newest` | `number` は番号昇順。`newest` は登録日時降順、同時刻なら番号降順 |

初期状態で `GET /recipes?q=回復薬` は001と002を返す。`GET /recipes?q=回復薬&materialId=7&categoryId=1&sort=number` で薬草を直接使う001だけが残る。

```json
{
  "totalCount": 12,
  "favoriteCount": 0,
  "items": [
    {"recipeId": 1, "recipeVersion": 1, "name": "回復薬", "categoryId": 1, "favorite": false}
  ]
}
```

`totalCount` は全作り方の件数、`favoriteCount` は全作り方のうち星付きの件数。どちらも絞り込み前の値を返す。0件も200で、全件が0なら「未登録」、マイリストで星付きが0なら「お気に入りなし」、それ以外で配列が空なら「該当なし」と表示する。行には表示用の4項目と星の更新に使う版を含める。

### 08　GET /recipes/{id}

`GET /recipes/2` で「回復薬グレート」を開く。`product` は[アイテム情報](#4-カテゴリと入力候補)。`outputQuantity` は完成個数、`memo` はこの作り方のメモ。`favorite` と `recipeVersion` は一覧と同じ値を返す。

```json
{
  "recipeId": 2,
  "recipeVersion": 1,
  "product": {
    "itemId": 18,
    "itemVersion": 1,
    "name": "回復薬グレート",
    "isMaterial": false,
    "recipeCount": 1,
    "categoryId": 1,
    "description": "体力を大きく回復する"
  },
  "outputQuantity": 1,
  "memo": "クエスト前に準備する",
  "favorite": false,
  "ingredients": [
    {
      "itemId": 2, "itemVersion": 1, "name": "回復薬", "quantity": 1, "hasRecipes": true,
      "sources": [
        {"sourceId": 2, "fieldName": null, "areaNo": null, "note": "物資補給所で購入"}
      ]
    },
    {
      "itemId": 6, "itemVersion": 1, "name": "ハチミツ", "quantity": 1, "hasRecipes": false,
      "sources": [
        {"sourceId": 6, "fieldName": "隔ての砂原", "areaNo": 8, "note": "採取"},
        {"sourceId": 7, "fieldName": "緋の森", "areaNo": 3, "note": "採取"}
      ]
    }
  ]
}
```

- `ingredients` は素材ID順で1種類1行。`quantity` は必要個数、`hasRecipes` は作り方の有無。`sources` は[入手先](#9-入手先の管理)の全件。入手先が複数でも必要個数を重ねて数えない。
- `product.recipeCount` が1なら削除・付け替えで元の完成品情報が消える。`product.isMaterial` が真なら素材名と入手先は残る。画面はこの2項目を使って確定前に影響を伝える。
- 存在しない番号は404。素材から開いた場合はその素材の詳細を取り直す。

```mermaid
sequenceDiagram
    participant V as Vue
    participant A as Go API
    V->>A: GET /recipes/2
    A-->>V: 回復薬グレートの詳細と必要素材
    V->>A: GET /materials/2
    A-->>V: 回復薬の入手先と作り方の候補
    alt 作り方が1件
        V->>A: GET /recipes/1
        A-->>V: 回復薬の詳細と薬草の入手先
    else 作り方が複数
        V->>V: 番号と必要素材を表示し、選んだ1件だけ取得
    else 作り方が0件
        V->>V: 入手先だけを表示
    end
```

例の `/recipes/2` の2は作り方の番号、`/materials/2` の2は素材のIDである。移動先は必ず応答中の対応するIDから組み立てる。

## 6. レシピの登録と編集

### 完成品と必要素材の指定

`product` と付け替え先の `replaceProduct` には次のいずれかのオブジェクトを使う。名称と既存IDの併記は受け付けない。

| 選択したもの | 必須 | 任意 | 保存する内容 |
| --- | --- | --- | --- |
| 新しい名前 | `name`、`categoryId` | `description` | 名前と完成品情報を作成 |
| 素材としてだけ存在するもの | `itemId`、`itemVersion`、`categoryId` | `description` | 名前を共有し、完成品情報を追加 |
| 登録済みの完成品 | `itemId`、`itemVersion` | なし | 既存の共有情報を維持。カテゴリや説明を指定したら422 |

`ingredients` は1件以上の配列。各行には `quantity` と、既存なら `itemId`・`itemVersion`、新規なら `name` が必須。既存の完成品を初めて素材にするときは、同じIDに素材の役割を追加する。登録中の新しい名前は保存まで画面だけに置く。

同じ要求内の同名の新規アイテムは1つのIDに解決する。同一素材が複数行にあれば422で該当行を示す。新規として送った名前が既にDBにあれば409 `NAME_CONFLICT` とし、既存候補を選び直す。名前の新規指定で別アイテムを上書きしない。

### 07　POST /recipes

`product`、`outputQuantity`、`ingredients` は必須。`memo` は任意で省略時は `null`。レシピ番号、星、登録日時はサーバーが設定する。初回は星なし。完成品、必要素材、作り方を1回の要求で保存する。

**例1　新しい完成品と素材を一緒に登録する。** 002と005を削除後、未使用になったハチミツの素材登録も削除した場合の例。回復薬は既存、ハチミツは新規として送る。

```json
{
  "product": {"name": "回復薬グレート", "categoryId": 1, "description": "体力を大きく回復する"},
  "outputQuantity": 1,
  "ingredients": [
    {"itemId": 2, "itemVersion": 1, "quantity": 1},
    {"name": "ハチミツ", "quantity": 1}
  ]
}
```

**例2　既存の完成品に別の作り方を追加する。** 初期状態で「回復薬」に薬草2個の作り方を加える。薬草1個は001と重複する。

```json
{
  "product": {"itemId": 2, "itemVersion": 1},
  "outputQuantity": 1,
  "ingredients": [{"itemId": 7, "itemVersion": 1, "quantity": 2}],
  "memo": null
}
```

例2の応答は201。`recipeId` は発行した番号、`productId` は保存先の `items.id`。両方の保存後の版を返す。画面は `GET /recipes/13` で保存した詳細を開く。

```json
{"recipeId": 13, "recipeVersion": 1, "productId": 2, "productVersion": 2}
```

番号は編集で変えず、欠番を詰めたり削除済みの番号を再利用したりしない。取り消し時は要求を送らない。保存途中で失敗した場合は新しい素材も残さない。

### 09　PATCH /recipes/{id}

`recipeVersion` と変更内容を送る。以下のうち少なくとも1項目を指定する。`productChanges` と `replaceProduct` の同時指定は422。元と同じ完成品を選んだ場合、画面は `replaceProduct` を送らない。別のアイテムと同じ名前への改名は409 `NAME_CONFLICT`。星は11で変更する。

| 変更項目 | 型と更新範囲 | `productVersion` |
| --- | --- | --- |
| `outputQuantity`、`memo` | 完成個数、任意の文字列。対象の作り方のみ変更 | この2項目だけなら不要 |
| `ingredients` | 登録と同形式の配列。指定時は必要素材の全行を置き換える | 必須 |
| `productChanges` | オブジェクト。`name`、`categoryId`、`description` のうち変更するものだけ。名称は兼用の素材にも、カテゴリ・説明は同じ完成品の全作り方に反映 | 必須 |
| `replaceProduct` | [完成品の指定](#完成品と必要素材の指定)と同形式の別アイテム。対象の作り方だけを移す | 元の版が必須。既存の移動先の版はオブジェクト内に指定 |

**改名と個数変更** — `PATCH /recipes/1` で「回復薬」を改名し、001の完成個数だけを変える。名前は002の必要素材にも反映される。

```json
{
  "recipeVersion": 1,
  "productVersion": 1,
  "productChanges": {"name": "回復薬・改"},
  "outputQuantity": 2
}
```

成功時は200で、登録時と同じ4項目を返す。

```json
{"recipeId": 1, "recipeVersion": 2, "productId": 2, "productVersion": 2}
```

**付け替え** — 例2の登録直後に `PATCH /recipes/13` で013だけを別の完成品に付け替える例。元の「回復薬」には001が残る。移動先の「解毒薬」のカテゴリと効果・説明を引き継ぐ。

```json
{
  "recipeVersion": 1,
  "productVersion": 2,
  "replaceProduct": {"itemId": 8, "itemVersion": 1}
}
```

```json
{"recipeId": 13, "recipeVersion": 2, "productId": 8, "productVersion": 2}
```

移動元に作り方が残らなければ[最後の1件を削除する場合](database.md#6-削除時の参照整合性)と同じ扱いにする。付け替えでレシピ番号、登録日時、星は変わらない。

### 配合の重複

登録・編集・付け替えでは、保存先の完成品の作り方から編集中の1件を除き、素材IDごとの必要個数を比較する。素材の種類と各個数がすべて同じなら保存しない。行の順番、完成個数、メモの差では別の配合にならない。

例えば例2の薬草を1個にすると409を返す。画面は `duplicateRecipeId` を最低3桁に整形し、必要素材の欄で既存の番号を示す。入力を残し、個数や素材を修正できるようにする。

```json
{
  "code": "DUPLICATE_RECIPE",
  "message": "同じ配合のレシピが登録されています。",
  "fields": [{"field": "ingredients", "message": "素材か個数を変更してください。"}],
  "duplicateRecipeId": 1
}
```

## 7. お気に入りとレシピ削除

**11　PUT `/recipes/2/favorite`** — `recipeVersion` と希望する `favorite`（真偽値）の両方が必須。解除は `false`。一覧と詳細で同じ状態を使う。

```json
{"recipeVersion": 1, "favorite": true}
```

成功は200。現行版で希望状態と一致していれば版を進めずに返す。古い版は星の状態にかかわらず409。成功後に一覧と詳細を更新し、解除した行をマイリストから外す。

```json
{"recipeId": 2, "recipeVersion": 2, "favorite": true}
```

**10　DELETE `/recipes/2?recipeVersion=2&productVersion=1`** — 上の星の変更後、詳細を確認して削除を確定した場合。両方の版が必須。キャンセル時は送らない。

成功は204。最後の作り方なら完成品情報も消す。必要だった素材と入手先は残る。対象が素材を兼ねる場合はその名前と素材登録も残る。409なら旧版の確認内容で削除せず、最新の詳細から確認し直す。404なら削除済みと案内する。

## 8. 素材の検索と管理

### 12　GET /materials

`GET /materials?q=ハチミツ` のように任意の文字列 `q` で素材名の部分一致検索を行う。未指定・空欄は全素材。素材登録があるアイテムだけをID昇順で返し、使用先が0件になっても残す。

```json
{
  "totalCount": 17,
  "items": [
    {
      "itemId": 6, "itemVersion": 1, "name": "ハチミツ", "hasRecipes": false,
      "sourceCount": 2,
      "firstSource": {"sourceId": 6, "fieldName": "隔ての砂原", "areaNo": 8, "note": "採取"}
    }
  ]
}
```

`totalCount` は検索前の素材総数。`sourceCount` は入手先の件数、`firstSource` は先頭の入手先で0件なら `null`。2件以上なら「ほか」を添える。`hasRecipes` はこの素材の作り方の有無。レシピ検索の候補では名前を表示し、選択時は `itemId` を06の `materialId` に渡す。

### 13　GET /materials/{id}

`GET /materials/2` で「回復薬」を開く。`usedByCount` はこの素材を使う作り方の件数。`recipes` はこの素材を完成品とする作り方を番号順に返す。例は薬草2個の013を追加した直後の状態。

```json
{
  "itemId": 2,
  "itemVersion": 2,
  "name": "回復薬",
  "usedByCount": 1,
  "sources": [
    {"sourceId": 2, "fieldName": null, "areaNo": null, "note": "物資補給所で購入"}
  ],
  "recipes": [
    {"recipeId": 1, "ingredients": [{"itemId": 7, "name": "薬草", "quantity": 1}]},
    {"recipeId": 13, "ingredients": [{"itemId": 7, "name": "薬草", "quantity": 2}]}
  ]
}
```

各候補は番号と必要素材のID・名前・個数を持つ。作り方が0件ならリンクを出さず、1件なら直接、複数なら選んだ `recipeId` で08を開く。候補の中に次の作り方を再帰的に展開しない。戻り先はVueで保持する。

### 14　PATCH /materials/{id}

`PATCH /materials/2` には `itemVersion` と変更後の `name` が必須。名前を共有する完成品と、この素材を使う全レシピに反映する。重複名は409 `NAME_CONFLICT` とし、別のアイテムに統合しない。

```json
{"itemVersion": 1, "name": "回復薬・改"}
```

成功時は200で素材のID、保存後の版と名前を返す。

```json
{"itemId": 2, "itemVersion": 2, "name": "回復薬・改"}
```

### 15　DELETE /materials/{id}

`DELETE /materials/2?itemVersion=1` のように素材の版を必ず指定する。`usedByCount` が1以上なら画面で操作を無効にし、サーバーでも削除直前に使用状況を検査する。使用中なら409 `MATERIAL_IN_USE`、素材登録がなければ404。

未使用なら素材登録と全入手先をまとめて削除して204を返す。完成品を兼ねていれば名前と作り方を維持し、役割が両方なくなった場合だけ共通名も削除する。

## 9. 入手先の管理

素材詳細とレシピ詳細の `sources` は `sourceId` 昇順。登録・編集は1件ずつ、以下の項目を送る。`sourceId` はサーバーが発行し、応答と個別操作のパスで使用する。

| 本文のキー | 型と条件 | 追加・編集時の扱い |
| --- | --- | --- |
| `itemVersion` | 親素材の版番号 | 必須。入手先専用の版は持たない |
| `fieldName` | 文字列、最大100文字または `null` | 採取フィールド名 |
| `areaNo` | 整数 0〜65,535 または `null` | 0も有効な入力として扱う |
| `note` | 文字列または `null` | 入手方法・メモ |

下3項目は任意で省略時は `null`。3項目すべて未設定なら422。メモだけでも保存できる。編集と削除では親素材IDと入手先IDの組を照合し、該当しなければ404。以下の3操作は続けて行う例。

**16　POST `/materials/6/sources`** — ハチミツの入手先に1件追加する。

```json
{"itemVersion": 1, "note": "購入"}
```

成功時は201。親のIDと更新後の版、保存した入手先を返す。

```json
{
  "itemId": 6, "itemVersion": 2,
  "source": {"sourceId": 19, "fieldName": null, "areaNo": null, "note": "購入"}
}
```

**17　PUT `/materials/6/sources/19`** — 対象1件の全内容を置き換える。残したい値も送る。ほかの入手先は変更しない。

```json
{"itemVersion": 2, "fieldName": "緋の森", "areaNo": 10, "note": "採取"}
```

成功時は200で追加時と同じ形式を返す。

```json
{
  "itemId": 6, "itemVersion": 3,
  "source": {"sourceId": 19, "fieldName": "緋の森", "areaNo": 10, "note": "採取"}
}
```

**18　DELETE `/materials/6/sources/19?itemVersion=3`** — 確認後に親素材の版を必ず指定し、この1件だけを削除する。成功は204。親の版も進むため続けて操作する前に13で再取得する。002と005の詳細にも残りの入手先だけが表示される。

## 10. エラー応答

画面はHTTPステータスと `code` で次の操作を決める。`message` の文言で分岐しない。以下は2番目の素材の必要個数が0のときの422。

```json
{
  "code": "VALIDATION_ERROR",
  "message": "入力内容を確認してください。",
  "fields": [
    {"field": "ingredients[1].quantity", "message": "1以上の整数を入力してください。"}
  ]
}
```

`code` と `message` は必須の文字列。入力欄を特定できるときだけ `fields` 配列を付け、各要素に `field`（項目名、配列は0始まり）と `message`（訂正の案内）を文字列で返す。`duplicateRecipeId` は[配合重複](#配合の重複)のときだけ必須。

| HTTP | `code` | 起きたことと画面の対応 |
| --- | --- | --- |
| 400 | `INVALID_REQUEST` | 入力形式やキーが不正。形式を見直す。自動再送しない |
| 401 | `INVALID_CREDENTIALS` | 本人確認に失敗。IDとパスワードのどちらが違うかは明かさず再入力を促す |
| 401 | `SESSION_REQUIRED` | 未ログイン・期限切れ・失効。個人データを隠しログイン画面へ移る |
| 403 | `REQUEST_FORBIDDEN` | 変更要求の送信元や専用ヘッダーを確認できない。操作を止め、正規の画面からの利用を案内 |
| 404 | `NOT_FOUND` | 指定した対象・参照先・親子の組がない。入力があれば保持し、元の一覧や候補を再取得 |
| 409 | `VERSION_CONFLICT` | 版が古い。入力を保持して最新値を別に取得し、比較する |
| 409 | `DUPLICATE_RECIPE` | 同じ完成品・配合がある。該当レシピ番号を表示 |
| 409 | `NAME_CONFLICT` | 名前が登録済み。新規入力は候補を再選択、改名は別の名前を案内 |
| 409 | `MATERIAL_IN_USE` | 必要素材として使用中。削除せず使用状況を再取得 |
| 422 | `VALIDATION_ERROR` | 必須漏れ、値の範囲外、素材行の重複など。入力を残し最初の該当欄へ移動 |
| 429 | `LOGIN_RATE_LIMITED` | ログイン受付を一時制限。`Retry-After` の秒数を表示 |
| 500 | `INTERNAL_ERROR` | 内部処理に失敗。利用者向けの案内とリクエストIDを表示 |
| 503 | `SERVICE_UNAVAILABLE` | DBなどを一時利用できない。入力を保ち、時間を置いて再確認 |
| 503 | `SAVE_OUTCOME_UNKNOWN` | 保存の確定結果を確認できない。保存状況を取得し直す |

### 競合したときの再取得

一覧検索で条件に一致しない場合は空の一覧を返す。変更時は入力形式・必須項目を確認した後、対象の存在、版、保存内容の順で確認する。例えば同時に同じ配合を追加し、先の保存で完成品の版が進んだ場合、後の要求はまず `VERSION_CONFLICT` になる。最新値を確認してから同じ配合を指定すれば `DUPLICATE_RECIPE` になる。

| 変更したかったもの | 409で版が古かった場合の照会先 |
| --- | --- |
| 既存の作り方、共有する完成品、星 | `GET /recipes/{id}` で対象と元の完成品を確認する |
| 登録・付け替え先、選択した必要素材 | `GET /items` の結果から選択時の `itemId` を探す。改名後も同じIDを使い、削除済みなら再選択する |
| 素材と入手先 | `GET /materials/{id}` で親の版と入手先の一覧を確認する。編集していた行は `sourceId` で探す |

一度に複数の項目を編集していた場合は、関係する照会先すべてを取り直す。版だけを差し替えて自動送信しない。

HTTP応答が届かなかった場合や、途中の機器が返した応答で成否を判定できない場合も、[成否不明時の確認](common-security.md#6-通信とエラーからの復帰)に従う。ステータスの使い分けは [HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-15) と [429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4) を参照する。
