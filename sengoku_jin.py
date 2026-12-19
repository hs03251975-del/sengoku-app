import psycopg2
import psycopg2.extras
import os
import json
import csv
from io import StringIO

from typing import Optional, List

from fastapi import (
    FastAPI,
    HTTPException,
    Body,
    Request,
    Form,
    UploadFile,
    File
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

PASSWORD = os.getenv("APP_PASSWORD")

# -----------------------------
# FastAPI アプリ
# -----------------------------
app = FastAPI()

@app.get("/debug")
def debug():
    return {"version": "latest"}
    
# CORS（スマホアクセス用）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# static フォルダ公開
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/login", response_class=HTMLResponse)
def login_page():
    return """
    <html>
    <body>

    <h2>戦国データベース</h2>

    <form action="/login" method="post">

        <input
            type="password"
            name="password"
            placeholder="パスワードを入力">
            
        <button type="submit">
            ログイン
        </button>
    </form>

    </body>
    </html>
    """

@app.post("/login")
def login(password: str = Form(...)):

    if PASSWORD and password.strip() == PASSWORD.strip():
        response = RedirectResponse("/", status_code=302)
        response.set_cookie("auth", "ok")
        return response

    return HTMLResponse("<h3>パスワードが違います</h3>")
# -----------------------------
# index.html を返す（API_BASE 置換）
# -----------------------------
@app.get("/", response_class=HTMLResponse)
def root(request: Request):

    if request.cookies.get("auth") != "ok":
        return RedirectResponse("/login")

    with open("static/index.html", "r", encoding="utf-8") as f:
        html = f.read()

    return html


# -----------------------------
# DB 接続
# -----------------------------
def get_db():
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=int(os.getenv("DB_PORT", "6543")),
        database=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        sslmode="require",
        connect_timeout=10
    )


# -----------------------------
# Pydantic モデル（index.html に完全対応）
# -----------------------------
class Person(BaseModel):
    id: Optional[int] = None
    name: str
    yomi: Optional[str] = None
    birth: Optional[str] = None
    death: Optional[str] = None
    origin: Optional[str] = None
    category: Optional[str] = None   # ★追加
    affiliation: Optional[str] = None  # 所属
    castle_id: Optional[int] = None
    castle: Optional[str] = None       # 居城
    territory: Optional[str] = None
    history: Optional[str] = None
    description: Optional[str] = None
    source: List[str] = Field(default_factory=list)
    father_id: Optional[int] = None
    mother_id: Optional[int] = None
    adoptive_father_id: Optional[int] = None
    adoptive_fathers: List[int] = Field(default_factory=list)
    adoptive_mother_id: Optional[int] = None
    spouse_id: Optional[int] = None
    lord_id: Optional[int] = None
    sibling_order: Optional[int] = None
    siblings: Optional[str] = None
    memo1: Optional[str] = None
    memo2: Optional[str] = None
    memo3: Optional[str] = None
    memo4: Optional[str] = None
    memo5: Optional[str] = None
    memo6: Optional[str] = None
    memo7: Optional[str] = None
    memo8: Optional[str] = None
    memo9: Optional[str] = None
    memo10: Optional[str] = None
    aliases: Optional[list] = []
    

# -----------------------------
# 空文字 → None に変換
# -----------------------------
def normalize_person(person: Person):
    if isinstance(person.source, str):
        if person.source.strip() == "":
            person.source = []
        else:
            person.source = [s.strip() for s in person.source.split(",") if s.strip()]

    if not person.source:
        person.source = []

    if person.yomi == "":
        person.yomi = None
    if person.birth == "":
        person.birth = None
    if person.death == "":
        person.death = None
    if person.origin == "":
        person.origin = None
    if hasattr(person, "description") and person.description == "":
        person.description = None
    if person.father_id == "":
        person.father_id = None
    if person.mother_id == "":
        person.mother_id = None
    if person.adoptive_father_id == "":
        person.adoptive_father_id = None
    if person.adoptive_mother_id == "":
        person.adoptive_mother_id = None
    if hasattr(person, "history") and person.history == "":
        person.history = None



# -----------------------------
# CRUD API
# -----------------------------
@app.get("/persons")
def list_persons():
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM persons")
    rows = cur.fetchall()
    conn.close()

    result = []
    for row in rows:
        d = dict(row)
        if d.get("source"):
            try:
                d["source"] = json.loads(d["source"])
            except:
                d["source"] = []
        else:
            d["source"] = []
        result.append(d)

    return result


@app.get("/person/{person_id}")
def get_person(person_id: int):
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM persons WHERE id=%s", (person_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Person not found")

    d = dict(row)
    if d.get("source"):
        try:
            d["source"] = json.loads(d["source"])
        except:
            d["source"] = []
    else:
        d["source"] = []

    return d

# -----------------------------
# 複数養父取得API
# -----------------------------
@app.get("/person/{person_id}/adoptive_fathers")
def get_adoptive_fathers(person_id: int):

    conn = get_db()

    try:
        cur = conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        cur.execute("""
            SELECT
                p.id,
                p.name
            FROM person_adoptive_parents ap

            JOIN persons p
              ON p.id = ap.parent_id

            WHERE ap.person_id = %s
              AND ap.parent_type = '養父'

            ORDER BY ap.id
        """, (person_id,))

        rows = cur.fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


@app.post("/person")
def create_person(person: Person = Body(...)):
    try:
        normalize_person(person)
        
        conn = get_db()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        cur.execute("""
        INSERT INTO persons (
            name, yomi, birth, death,
            origin, category, affiliation, castle_id, castle,
            territory, history, description, source,
            memo1, memo2, memo3, memo4, memo5,
            memo6, memo7, memo8, memo9, memo10,
            father_id, mother_id, adoptive_father_id, adoptive_mother_id, 
            spouse_id, lord_id, sibling_order, siblings
        ) VALUES (
            %(name)s, %(yomi)s, %(birth)s, %(death)s,
            %(origin)s, %(category)s, %(affiliation)s, %(castle_id)s, %(castle)s,
            %(territory)s, %(history)s, %(description)s, %(source)s,
            %(memo1)s, %(memo2)s, %(memo3)s, %(memo4)s, %(memo5)s,
            %(memo6)s, %(memo7)s, %(memo8)s, %(memo9)s, %(memo10)s,
            %(father_id)s, %(mother_id)s, %(adoptive_father_id)s, %(adoptive_mother_id)s, 
            %(spouse_id)s, %(lord_id)s, %(sibling_order)s, %(siblings)s
        )
        """, {
            "name": person.name,
            "yomi": person.yomi,
            "birth": person.birth,
            "death": person.death,
            "origin": person.origin,
            "category": person.category,
            "affiliation": person.affiliation,
            "castle_id": person.castle_id,
            "castle": person.castle,
            "territory": person.territory,
            "history": person.history,
            "description": person.description,
            "source": json.dumps(person.source),
            "memo1": person.memo1,
            "memo2": person.memo2,
            "memo3": person.memo3,
            "memo4": person.memo4,
            "memo5": person.memo5,
            "memo6": person.memo6,
            "memo7": person.memo7,
            "memo8": person.memo8,
            "memo9": person.memo9,
            "memo10": person.memo10,
            "father_id": person.father_id,
            "mother_id": person.mother_id,
            "adoptive_father_id": person.adoptive_father_id,
            "adoptive_mother_id": person.adoptive_mother_id,
            "spouse_id": person.spouse_id,
            "lord_id": person.lord_id,
            "sibling_order": person.sibling_order,
            "siblings": person.siblings
        })

        cur.execute("SELECT currval(pg_get_serial_sequence('persons','id'))")
        person_id = cur.fetchone()["currval"]

        for a in person.aliases or []:

            cur.execute("""
                INSERT INTO person_aliases
                (
                    person_id,
                    alias_name,
                    alias_type
                )
                VALUES (%s,%s,%s)
            """, (
                person_id,
                a.get("alias_name"),
                a.get("alias_type")
            ))

        for father_id in set(person.adoptive_fathers):
            cur.execute("""
                INSERT INTO person_adoptive_parents
                    (person_id, parent_id, parent_type)
                VALUES (%s, %s, '養父')
                ON CONFLICT (person_id, parent_id, parent_type)
                DO NOTHING
            """, (person_id, father_id))

        conn.commit()
        conn.close()

        return {"status": "ok"}

    except Exception as e:
        print("❌ ERROR:", e)   # ← これ重要
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/person/{person_id}")
def update_person(person_id: int, person: Person = Body(...)):
    normalize_person(person)

    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    cur.execute("""
        UPDATE persons SET
            name=%s, yomi=%s, birth=%s, death=%s,
            origin=%s, category=%s, affiliation=%s, castle_id=%s, castle=%s,
            territory=%s, history=%s, description=%s, source=%s,
            memo1=%s, memo2=%s, memo3=%s, memo4=%s, memo5=%s, memo6=%s, 
            memo7=%s, memo8=%s, memo9=%s, memo10=%s,
            father_id=%s, mother_id=%s, adoptive_father_id=%s, adoptive_mother_id=%s, 
            spouse_id=%s, lord_id=%s, sibling_order=%s, siblings=%s
        WHERE id=%s
    """, (
        person.name, person.yomi, person.birth, person.death,
        person.origin, person.category, person.affiliation, person.castle_id, person.castle,
        person.territory, person.history, person.description, json.dumps(person.source),

        person.memo1, person.memo2, person.memo3, person.memo4, person.memo5, person.memo6, 
        person.memo7, person.memo8, person.memo9, person.memo10,

        person.father_id, person.mother_id, person.adoptive_father_id, person.adoptive_mother_id, person.spouse_id, person.lord_id, person.sibling_order, person.siblings,
        person_id
    ))

    cur.execute("""
        DELETE FROM person_aliases
        WHERE person_id = %s
    """, (person_id,))

    for a in person.aliases or []:

        cur.execute("""
            INSERT INTO person_aliases
            (
                person_id,
                alias_name,
                alias_type
            )
            VALUES (%s,%s,%s)
        """, (
            person_id,
            a.get("alias_name"),
            a.get("alias_type")
        ))

        # 複数養父の既存登録を削除
    cur.execute("""
        DELETE FROM person_adoptive_parents
        WHERE person_id = %s
        AND parent_type = '養父'
    """, (person_id,))

    # 複数養父を再登録
    for father_id in set(person.adoptive_fathers):
        cur.execute("""
            INSERT INTO person_adoptive_parents
                (person_id, parent_id, parent_type)
            VALUES (%s, %s, '養父')
            ON CONFLICT (person_id, parent_id, parent_type)
            DO NOTHING
        """, (person_id, father_id))
    
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.get("/person/{person_id}/children")
def get_children(person_id: int):
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    cur.execute("""
        SELECT id, name
        FROM persons
        WHERE (
            father_id = %s
            OR mother_id = %s
        )
        AND id <> %s
        ORDER BY sibling_order NULLS LAST,
                 birth ASC
    """, (
        person_id,
        person_id,
        person_id
    ))

    children = cur.fetchall()
    conn.close()

    return children

@app.get("/person/{person_id}/siblings")
def get_siblings(person_id: int):
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    cur.execute("SELECT father_id, mother_id FROM persons WHERE id=%s", (person_id,))
    row = cur.fetchone()

    if not row:
        return []

    father_id = row["father_id"]
    mother_id = row["mother_id"]

    cur.execute("""
        SELECT id, name FROM persons
        WHERE (father_id = %s OR mother_id = %s)
        AND id != %s
        ORDER BY sibling_order NULLS LAST, birth ASC
    """, (father_id, mother_id, person_id))

    siblings = cur.fetchall()
    conn.close()

    return siblings

@app.delete("/person/{person_id}")
def delete_person(person_id: int):
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("DELETE FROM persons WHERE id=%s", (person_id,))
    conn.commit()
    conn.close()
    return {"status": "ok"}


# -----------------------------
# CSVバックアップ
# -----------------------------
@app.get("/export")
def export_csv():

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT
            p.*,

            COALESCE(
                STRING_AGG(
                    a.alias_type || ':' || a.alias_name,
                    ' | '
                ),
                ''
            ) AS aliases

        FROM persons p

        LEFT JOIN person_aliases a
            ON p.id = a.person_id

        GROUP BY p.id

        ORDER BY p.id
    """)

    rows = cur.fetchall()

    conn.close()

    output = StringIO()

    if rows:

        writer = csv.DictWriter(
            output,
            fieldnames=rows[0].keys()
        )

        writer.writeheader()

        for row in rows:
            writer.writerow(dict(row))

    return Response(
        content="\ufeff" + output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
            "attachment; filename=sengoku_persons.csv"
        }
    )

# -----------------------------
# JSONバックアップ
# -----------------------------
@app.get("/export_json")
def export_json():

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("SELECT * FROM persons")

    rows = cur.fetchall()

    data = []

    for row in rows:
        item = dict(row)

        if item.get("source"):
            try:
                item["source"] = json.loads(item["source"])
            except:
                pass

        # ★別名取得
        cur2 = conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        cur2.execute("""
            SELECT
                 alias_name,
                 alias_type
            FROM person_aliases
            WHERE person_id=%s
            ORDER BY id
        """, (item["id"],))

        item["aliases"] = cur2.fetchall()
        cur2.close()

        # 複数養父を取得
        cur3 = conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        cur3.execute("""
            SELECT parent_id
            FROM person_adoptive_parents
            WHERE person_id = %s
              AND parent_type = '養父'
            ORDER BY id
        """, (item["id"],))

        item["adoptive_fathers"] = [
            row["parent_id"]
            for row in cur3.fetchall()
        ]

        cur3.close()

        data.append(item)

    conn.close()

    return Response(
        content=json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
            default=str
        ),
        media_type="application/json",
        headers={
            "Content-Disposition":
            "attachment; filename=sengoku_persons.json"
        }
    )

# -----------------------------
# JSON復元
# -----------------------------
@app.post("/import_json")
async def import_json(file: UploadFile = File(...)):

    try:
        content = await file.read()

        data = json.loads(
            content.decode("utf-8-sig")
        )

    except (UnicodeError, json.JSONDecodeError):
        raise HTTPException(
            status_code=400,
            detail="JSONファイルの形式が正しくありません"
        )

    if not isinstance(data, list):
        raise HTTPException(
            status_code=400,
            detail="JSONは人物データの配列にしてください"
        )

    conn = get_db()

    try:
        cur = conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        # 復元対象の項目
        columns = [
            "name",
            "yomi",
            "birth",
            "death",
            "origin",
            "category",
            "affiliation",
            "castle_id",
            "castle",
            "territory",
            "history",
            "description",
            "source",
            "father_id",
            "mother_id",
            "adoptive_father_id",
            "adoptive_mother_id",
            "spouse_id",
            "lord_id",
            "sibling_order",
            "siblings",
            "memo1",
            "memo2",
            "memo3",
            "memo4",
            "memo5",
            "memo6",
            "memo7",
            "memo8",
            "memo9",
            "memo10"
        ]

        # すべての人物を先に登録・更新する
        # 親子関係などの参照先が存在するようにする
        for person in data:

            if not isinstance(person, dict):
                raise ValueError(
                    "人物データの形式が不正です"
                )

            if not person.get("id"):
                raise ValueError(
                    "人物IDがありません"
                )

            if not person.get("name"):
                raise ValueError(
                    "人物名がありません"
                )

            # 既存人物がいるか確認
            cur.execute("""
                SELECT *
                FROM persons
                WHERE id = %s
            """, (person["id"],))

            existing = cur.fetchone()

            values = {}

            for col in columns:

                if col in person:
                    values[col] = person[col]

                elif existing:
                    values[col] = existing[col]

                else:
                    values[col] = None

            # sourceをJSON文字列に変換
            source = values.get("source")

            if source is None:
                source = []

            if isinstance(source, str):
                try:
                    source = json.loads(source)
                except json.JSONDecodeError:
                    source = [
                        s.strip()
                        for s in source.split(",")
                        if s.strip()
                    ]

            values["source"] = json.dumps(
                source,
                ensure_ascii=False
            )

            values["id"] = person["id"]

            # INSERT文を生成
            column_names = ["id"] + columns

            insert_columns = ", ".join(
                column_names
            )

            placeholders = ", ".join(
                f"%({col})s"
                for col in column_names
            )

            # 既存人物の全項目を更新
            update_columns = [
                f"{col} = EXCLUDED.{col}"
                for col in columns
            ]

            update_sql = ", ".join(
                update_columns
            )

            sql = f"""
                INSERT INTO persons (
                    {insert_columns}
                )
                VALUES (
                    {placeholders}
                )
                ON CONFLICT (id)
                DO UPDATE SET
                    {update_sql}
            """

            cur.execute(sql, values)

        # 別名と複数養父を復元
        for person in data:

            person_id = person["id"]

            # -------------------------
            # 別名復元
            # -------------------------
            if "aliases" in person:

                cur.execute("""
                    DELETE FROM person_aliases
                    WHERE person_id = %s
                """, (person_id,))

                for alias in person["aliases"] or []:

                    cur.execute("""
                        INSERT INTO person_aliases
                        (
                            person_id,
                            alias_name,
                            alias_type
                        )
                        VALUES (%s, %s, %s)
                    """, (
                        person_id,
                        alias.get("alias_name"),
                        alias.get("alias_type")
                    ))

            # -------------------------
            # 複数養父復元
            # -------------------------
            if "adoptive_fathers" in person:

                cur.execute("""
                    DELETE FROM person_adoptive_parents
                    WHERE person_id = %s
                      AND parent_type = '養父'
                """, (person_id,))

                father_ids = (
                    person.get("adoptive_fathers")
                    or []
                )

                for father_id in set(father_ids):

                    if father_id is None:
                        continue

                    cur.execute("""
                        INSERT INTO person_adoptive_parents
                        (
                            person_id,
                            parent_id,
                            parent_type
                        )
                        VALUES (%s, %s, '養父')
                        ON CONFLICT (
                            person_id,
                            parent_id,
                            parent_type
                        )
                        DO NOTHING
                    """, (
                        person_id,
                        father_id
                    ))

        # IDの自動採番を調整
        cur.execute("""
            SELECT setval(
                pg_get_serial_sequence(
                    'persons',
                    'id'
                ),
                COALESCE(
                    (SELECT MAX(id) FROM persons),
                    1
                ),
                EXISTS (
                    SELECT 1 FROM persons
                )
            )
        """)

        conn.commit()

        return {
            "status": "ok",
            "count": len(data)
        }

    except Exception as e:

        conn.rollback()

        print("JSON IMPORT ERROR:", e)

        raise HTTPException(
            status_code=500,
            detail="JSON復元に失敗しました"
        )

    finally:
        conn.close()

# -----------------------------
# 別名取得
# -----------------------------
@app.get("/person/{person_id}/aliases")
def get_aliases(person_id: int):

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT
            id,
            alias_name,
            alias_type,
            memo
        FROM person_aliases
        WHERE person_id = %s

        ORDER BY
        CASE alias_type
            WHEN '幼名' THEN 1
            WHEN '諱' THEN 2
            WHEN '通称' THEN 3
            WHEN '法号' THEN 4
            WHEN '官途名' THEN 5
            WHEN '受領名' THEN 6
            WHEN '官位' THEN 7
            WHEN '改名前' THEN 8
            WHEN '改名後' THEN 9
            WHEN '異称' THEN 10
            WHEN 'その他' THEN 11
            ELSE 99
        END,
        id
    """, (person_id,))

    rows = cur.fetchall()

    conn.close()

    return rows

@app.post("/castle")
def create_castle(data: dict = Body(...)):

    if not data.get("name"):
        raise HTTPException(
            status_code=400,
            detail="城名必須"
        )

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        INSERT INTO castles
        (
            name,
            yomi,
            province,
            location,
            description
        )
        VALUES (%s,%s,%s,%s,%s)
    """, (
        data.get("name"),
        data.get("yomi"),
        data.get("province"),
        data.get("location"),
        data.get("description")
    ))

    conn.commit()
    conn.close()

    return {"status":"ok"}

# -----------------------------
# 城一覧取得
# -----------------------------
@app.get("/castles")
def get_castles():

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT
            id,
            name,
            yomi,
            province,
            location,
            description
        FROM castles
        ORDER BY name
    """)

    rows = cur.fetchall()

    conn.close()

    return rows

@app.get("/castle/{castle_id}")
def get_castle(castle_id: int):

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT *
        FROM castles
        WHERE id=%s
    """, (castle_id,))

    row = cur.fetchone()

    conn.close()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="城が存在しません"
        )

    return row

@app.put("/castle/{castle_id}")
def update_castle(
    castle_id: int,
    data: dict = Body(...)
):

    conn = get_db()

    cur = conn.cursor()

    cur.execute("""
        UPDATE castles
        SET
            name=%s,
            yomi=%s,
            province=%s,
            location=%s,
            description=%s
        WHERE id=%s
    """, (

        data.get("name"),
        data.get("yomi"),
        data.get("province"),
        data.get("location"),
        data.get("description"),
        castle_id

    ))

    conn.commit()
    conn.close()

    return {"status": "ok"}

@app.delete("/castle/{castle_id}")
def delete_castle(castle_id: int):

    conn = get_db()

    cur = conn.cursor()

    cur.execute("""
        DELETE
        FROM castles
        WHERE id=%s
    """, (castle_id,))

    conn.commit()
    conn.close()

    return {"status": "ok"}

# -----------------------------
# 合戦一覧取得
# -----------------------------
@app.get("/battles")
def get_battles():

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT *
        FROM battles
        ORDER BY battle_date
    """)

    rows = cur.fetchall()

    conn.close()

    return rows

@app.get("/battle/{battle_id}")
def get_battle(battle_id: int):

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT *
        FROM battles
        WHERE id=%s
    """, (battle_id,))

    row = cur.fetchone()

    conn.close()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="合戦が存在しません"
        )

    return row

@app.post("/battle")
def create_battle(data: dict = Body(...)):

    conn = get_db()

    cur = conn.cursor()

    cur.execute("""
        INSERT INTO battles
        (
            name,
            yomi,
            battle_date,
            province,
            location,
            description
        )
        VALUES (%s,%s,%s,%s,%s,%s)
        RETURNING id
    """, (

        data.get("name"),
        data.get("yomi"),
        data.get("battle_date"),
        data.get("province"),
        data.get("location"),
        data.get("description")

    ))

    battle_id = cur.fetchone()[0]

    groups = data.get("groups", [])

    for g in groups:

        group_name = g.get("group_name")

        if not group_name:
            continue

        cur.execute("""
            INSERT INTO battle_groups
            (
                battle_id,
                group_name
            )
            VALUES (%s,%s)
            RETURNING id
        """, (
            battle_id,
            group_name
        ))

        group_id = cur.fetchone()[0]

        members = g.get("members", [])

        for person_id in members:

            cur.execute("""
                INSERT INTO battle_group_persons
                (
                    battle_group_id,
                    person_id
                 )
                 VALUES (%s,%s)
             """, (
                group_id,
                person_id
             ))

    conn.commit()
    conn.close()

    return {"status":"ok"}



@app.put("/battle/{battle_id}")
def update_battle(
    battle_id: int,
    data: dict = Body(...)
):

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        UPDATE battles
        SET
            name=%s,
            yomi=%s,
            battle_date=%s,
            province=%s,
            location=%s,
            description=%s
        WHERE id=%s
    """, (

        data.get("name"),
        data.get("yomi"),
        data.get("battle_date"),
        data.get("province"),
        data.get("location"),
        data.get("description"),
        battle_id

    ))

    cur.execute("""
        DELETE FROM battle_group_persons
        WHERE battle_group_id IN (
            SELECT id
            FROM battle_groups
            WHERE battle_id=%s
        )
    """, (battle_id,))

    cur.execute("""
        DELETE FROM battle_groups
        WHERE battle_id=%s
    """, (battle_id,))
    
    groups = data.get("groups", [])

    for g in groups:

        group_name = g.get("group_name")

        if not group_name:
            continue

        cur.execute("""
            INSERT INTO battle_groups
            (
                battle_id,
                group_name
            )
            VALUES (%s,%s)
            RETURNING id
        """, (
            battle_id,
            group_name
        ))

        group_id = cur.fetchone()[0]

        members = g.get("members", [])

        for person_id in members:

            cur.execute("""
                INSERT INTO battle_group_persons
                (
                    battle_group_id,
                    person_id
                )
                VALUES (%s,%s)
            """, (
                group_id,
                person_id
            ))
            
    conn.commit()
    conn.close()

    return {"status":"ok"}

@app.get("/battle/{battle_id}/detail")
def get_battle_detail(battle_id: int):

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT
            bg.id,
            bg.group_name,
            p.id AS person_id,
            p.name
        FROM battle_groups bg

        LEFT JOIN battle_group_persons bgp
          ON bg.id = bgp.battle_group_id

        LEFT JOIN persons p
          ON p.id = bgp.person_id

        WHERE bg.battle_id = %s

        ORDER BY bg.id, p.name
    """, (battle_id,))

    rows = cur.fetchall()

    conn.close()

    return rows

@app.get("/battle_group/{group_id}/persons")
def get_battle_group_persons(group_id: int):

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT
            bgp.id,
            p.id AS person_id,
            p.name,
            p.yomi
        FROM battle_group_persons bgp

        JOIN persons p
             ON p.id = bgp.person_id

        WHERE bgp.battle_group_id = %s

        ORDER BY p.yomi
    """, (group_id,))

    rows = cur.fetchall()

    conn.close()

    return rows

@app.get("/person/{person_id}/battles")
def get_person_battles(person_id: int):

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT
            b.id,
            b.name,
            b.battle_date,
            bg.group_name
        FROM battle_group_persons bgp

        JOIN battle_groups bg
          ON bg.id = bgp.battle_group_id

        JOIN battles b
          ON b.id = bg.battle_id

        WHERE bgp.person_id = %s

        ORDER BY b.battle_date
    """, (person_id,))

    rows = cur.fetchall()

    conn.close()

    return rows

@app.post("/battle_group/{group_id}/person")
def add_person_to_group(
    group_id: int,
    data: dict = Body(...)
):

    conn = get_db()

    cur = conn.cursor()

    cur.execute("""
        INSERT INTO battle_group_persons
        (
            battle_group_id,
            person_id
        )
        VALUES (%s,%s)
    """, (
        group_id,
        data.get("person_id")
    ))

    conn.commit()
    conn.close()

    return {"status":"ok"}

@app.delete("/battle/{battle_id}")
def delete_battle(battle_id: int):

    conn = get_db()

    cur = conn.cursor()

    cur.execute("""
        DELETE FROM battle_group_persons
        WHERE battle_group_id IN (
            SELECT id
            FROM battle_groups
            WHERE battle_id=%s
        )
    """, (battle_id,))

    cur.execute("""
        DELETE FROM battle_groups
        WHERE battle_id=%s
    """, (battle_id,))

    cur.execute("""
        DELETE FROM battles
        WHERE id=%s
    """, (battle_id,))

    conn.commit()
    conn.close()

    return {"status":"ok"}

@app.delete("/battle_group_person/{id}")
def delete_group_person(id: int):

    conn = get_db()

    cur = conn.cursor()

    cur.execute("""
        DELETE
        FROM battle_group_persons
        WHERE id=%s
    """, (id,))

    conn.commit()
    conn.close()

    return {"status":"ok"}


# -----------------------------
# 名前検索 API
# -----------------------------
@app.get("/search")
def search_persons(q: str):

    keyword = f"%{q}%"

    conn = get_db()

    cur = conn.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    cur.execute("""
        SELECT DISTINCT
            p.id,
            p.name,
            p.yomi,
            p.birth,
            p.death,
            p.category,
            p.affiliation,
            p.castle,
            p.origin,
            p.description
        FROM persons p

        LEFT JOIN person_aliases a
            ON p.id = a.person_id

        WHERE
            p.name ILIKE %s
            OR p.yomi ILIKE %s
            OR a.alias_name ILIKE %s

        ORDER BY p.name

        LIMIT 100
    """, (
        keyword,
        keyword,
        keyword
    ))

    rows = cur.fetchall()

    cur.close()
    conn.close()

    return rows
