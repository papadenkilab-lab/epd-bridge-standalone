#!/usr/bin/env python3
"""
OCI等の素のサーバーで動かす単体版エントリポイント (HA不要)。
環境変数 (.env) で設定し、pull型フィードサーバーとして動く:
  - bridge.py で共有アルバムから変換し、DATA_DIR/spool に bin を置く
  - フィードサーバーが /feed/list.txt, /feed/<name>.bin, /feed/ack を提供する
  - ESP32ファーム v2.5 のバックアップフィード先として使う想定
    (メイン=自宅HAアドオン、バックアップ=このサーバー)

環境変数:
  ALBUM_URL (カンマ/改行で複数可。v1.26: 未設定でも起動し、写真の
  取得・変換だけを止めてフィードと調整WebUIは動く), API_TOKEN (ESP32と共通のトークン),
  FEED_PORT=8766, DATA_DIR=/data, INTERVAL_MINUTES=60, LIMIT_PER_CYCLE=5,
  MODE=new|mix, NEWEST_PER_CYCLE=3, RANDOM_PER_CYCLE=2, ASPECT=all,
  ORIENTATION=landscape, PORTRAIT_ROTATE=-90, FIT=blur, VIDEOS=skip,
  BURST_WINDOW_SEC=30 (連射とみなす撮影間隔・秒。0で無効),
  ESP32_URL (任意、カンマ区切り・'|パネル' サフィックス可。調整WebUIの
  指定送信の送信先として使う),
  PEER_URL / PEER_TOKEN (任意、v1.13。連携先サーバーの調整WebUI URLと
  その認証トークン。HAアドオンと単体版で同じ写真を二重に送らないための
  連携で、通常はHA側だけに相手 (Altare) を設定し、Altare側は空のまま
  (HAから送られてくるキーを peer_seen.json で受け取るだけ) にする。
  PEER_TOKEN が空なら API_TOKEN と同じ値を使う),
  HA_URL (任意、v1.25。調整WebUIのメイン画面下部に Home Assistant への
  リンクを出すためのURL。例: https://home.example.org/app/local_gphotos_epd_bridge
  未設定ならリンクは出ない),
  デバイス登録 (v1.25): DATA_DIR/devices.json を調整WebUIの「デバイス登録」
  で管理する。登録した Push デバイスは ESP32_URL の指定との和集合で
  配信対象になり、拠点名は画面の表示名に使われる (bridge が毎サイクル
  読み直す),
  日本語フォント (v1.25): Noto Sans JP をアプリ直下に同梱し、帯・日付・
  場所・メッセージの描画に使う (システムフォントに依存しない),
  リモート管理 (v1.15): 単体版は調整WebUIに /api/remote/* (ハートビート
  取得・.env 取得/保存・zip更新・今すぐ配信) を持ち、HA側の「リモート
  (Altare)」画面から X-API-Token 認証で操作できる。PEER_URL を設定した
  単体版同士でも同じ画面が使える,
  運用設定 (v1.16): DATA_DIR/ops_settings.json を調整WebUIから編集でき、
  bridge が毎サイクル読み直して env より優先する (INTERVAL_MINUTES /
  LIMIT_PER_CYCLE / MODE / NEWEST_PER_CYCLE / RANDOM_PER_CYCLE /
  BURST_WINDOW_SEC / DELIVERY_MODE / PANELS が対象)。基本の配送方式は
  pull で、ESP32_URL が設定されていれば運用設定で push/both への
  切り替えもできる。スプール削除時はフィードの ack 待ち帳簿も消す,
  v1.22: 帯のサーバー側合成 (スプライス) を廃止し、帯は常に ESP32
  側で写真の上に合成する方式に一本化。フィードの bin 応答は帯を
  差し替えずスプールの基礎データをそのまま返す (FW 版数による
  出し分けも廃止)。帯ファイル (/feed/weather/) は、端末ごとの帯表示
  設定 (DATA_DIR/band_devices.json、OFF の端末だけを記録) が ON の
  端末にだけ返し、OFF の端末にはマニフェスト自体を返さない (端末
  側の鮮度切れで最大6時間以内に自動で表示されなくなる)。FW v2.11
  未満の端末には帯は届かない (帯の表示にはファームウェア更新が必要),
  v1.21: メッセージボード (DATA_DIR/messages.json、調整WebUIで管理)。
  調整値 msg_board が ON の間、期間中のメッセージが天気の帯の代わりに
  表示される (端末ごとに判定し、天気より優先。メッセージの
  merge_weather が ON なら天気も一緒に表示)。帯ファイルの生成時刻は
  鮮度 (生成+6時間) を切らさないよう5時間刻みで更新して再公開する,
  v1.20: 調整WebUIの全ページに実行中バージョン (bridge.VERSION) を
  表示し、/remote では連携先の版数も併記する (相手が旧版なら「不明」)。
  プレビューの写真選択にも aspect が効くよう修正。天気帯は太陽アイコン
  を赤色にし、時間別データから前半・後半の代表区分が違う日に
  「晴れ後曇り」のような時間変化の文言と2アイコン表示を追加,
  v1.19: 運用設定の対象に変換系 (ASPECT / FIT / ORIENTATION /
  PORTRAIT_ROTATE) と失敗通知 (ALERT_AFTER_FAILURES) を追加。変換系は
  bridge が毎サイクル、失敗通知のしきい値は監視ループがチェックの
  たびに読み直して反映する。調整WebUIはプレビューを変換調整の直後へ
  移動し、設定系カードを折りたたみ (初期は閉) にした,
  v1.17: デバイス別アルバム (DATA_DIR/device_albums.json、Push先のみ)、
  撮影場所の重ね表示 (EXIF GPS → 逆ジオコーディング)、天気予報の帯
  パッチ (フィードの bin 応答は取得時点で帯だけ差し替え、スプール上の
  基礎ファイルは天気なしのまま)。詳細は bridge.py / adjust_ui.py,
  v1.18: 天気のデバイス側合成。/feed/weather/<デバイス名>.bin と
  /feed/weather/<デバイス名>.json (マニフェスト) の専用経路を追加し、
  端末は自分の地域の天気ファイルを別に取得する (list.txt には含め
  ない)。FW v2.11+ と判別できる端末 (ハートビートの device_id →
  FW版数) には bin 応答で帯を差し替えず、二重に天気を付けない。
  デバイス別の地域は DATA_DIR/device_weather.json、
  PANELS=変換対象パネル (カンマ区切り、既定 gdep073e01,gdeb0709e01 の両方),
  PANEL=調整WebUIの既定パネル (gdep073e01|gdeb0709e01),
  PULL_EXPECTED_DEVICES=1 (gdep用), PULL_EXPECTED_DEVICES_GDEB=1 (gdeb用),
  ALERT_WEBHOOK_URL (任意。Discord Webhook等。フィード無応答/復旧を通知)
  ALERT_AFTER_FAILURES (任意、既定1。フィード無応答のチェックが何回
  連続したら通知するか。運用設定の同項目があればそちらが優先)
  HB_ALERT_HOURS (任意、既定26。ハートビートの最終受信からこの時間
  を超えた端末を1回だけ Webhook 通知する。0以下で無効。v1.29)
  遠隔設定配信 (v1.29): DATA_DIR/device_configs.json をフィード
  サーバーが /devcfg/<device_id>.json で配信し、端末の適用結果を
  /devcfg_ack で記録する。予約と検証は調整WebUIの「端末設定の
  遠隔配信」画面で行う (FW v2.20+ の端末が対象)
  天気帯 (v1.30): 表示バリエーション (weather_style)、帯のサイズ
  (band_height)、予報の有効期限 (weather_valid_hours) は調整値
  (adjust.json) で変更でき、マニフェストの valid_hours で端末
  (FW v2.21+) の鮮度判定にも反映される
  天気帯 (v1.30.1): バリエーションの調整 (カーブ矢印の小型化と
  2日分表示、午前・午後は今からの12時間×2枠+AM/PM+日付+最低
  気温、1時間ごとは夜の晴れを月マークに) と複数選択ローテー
  ション (weather_styles。生成サイクルごとに順送り)

両パネル同時生成 (v1.10): スプールには <写真キー>_gdep.bin / _gdeb.bin が
混在する。/feed/list.txt は現行ファーム互換のため gdep のみを返し、
/feed/<パネル名>/list.txt でパネル別一覧を返す。ack の期待台数はパネル別。
"""
import hashlib
import hmac
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge  # noqa: E402
try:
    import adjust_ui  # noqa: E402  調整WebUI (失敗しても本体は止めない)
except Exception as _e:  # pragma: no cover
    adjust_ui = None
    print(f"[epd-feed] adjust-ui import failed: {_e}", flush=True)

FEED_STATE = {"last_contact": time.time(), "token": "", "acks": {},
              "expected": 1, "expected_gdeb": 1}


def _set_tz_jst():
    """v1.33 (①): プロセスのローカル時刻を JST に統一する。
    単体版は UTC で動くことがあるため、strftime 等の localtime 書式が
    そのままでは UTC 表示になっていた。"""
    os.environ["TZ"] = "Asia/Tokyo"
    if hasattr(time, "tzset"):
        time.tzset()

# スプール削除 (調整WebUI) のときに ack 待ち帳簿も一緒に消す (v1.16)
if adjust_ui is not None:
    adjust_ui.SPOOL_DELETE_HOOKS.append(
        lambda names: [FEED_STATE["acks"].pop(n, None) for n in names])

# スプール内のファイル名サフィックス -> パネル名 (bridge.py の PANEL_SUFFIX と対応)
PANEL_LIST_SUFFIX = {"gdep073e01": "_gdep.bin", "gdeb0709e01": "_gdeb.bin"}

# v1.38.3: /feed/list.txt で一度に返す件数の上限。端末は先頭から
# 処理して ack で消していくため、先頭から切っても繰り上がりで
# 取りこぼしは起きない。端末側が一覧全文をメモリに保持する負担と、
# 応答サイズを抑えるための上限 (端末の1周期の完了上限は5件)。
FEED_LIST_MAX = 50


# デバイス別変種ファイル (v1.32、⑦): <写真キー>_<パネル接尾>_dv<6字>.bin
_DV_BIN_RE = re.compile(r"_(gdep|gdeb)_dv[0-9a-f]{6}\.bin$")


def panel_of_bin(name: str):
    """ファイル名のパネルサフィックスからパネル名を返す (サフィックス無しは None)。"""
    m = _DV_BIN_RE.search(name)
    if m:
        return "gdep073e01" if m.group(1) == "gdep" else "gdeb0709e01"
    for panel, suffix in PANEL_LIST_SUFFIX.items():
        if name.endswith(suffix):
            return panel
    return None


def is_variant_bin(name: str) -> bool:
    """デバイス別変種ファイルかどうか (v1.32、⑦)。"""
    return bool(_DV_BIN_RE.search(name))


def favorites_txt_body(fav_path: Path) -> bytes:
    """お気に入り一覧 (favorites.json) を /feed/favorites.txt の本文にする。
    端末はプル同期のついでにこれを取得し、自動削除の保護に使う (v1.12)。
    v1.33 (②): 旧名 (ID名) で保存されたお気に入りは、対応表
    (photo_index.json) で撮影日時ベースの新名へ読み替えて返す。"""
    try:
        names = json.loads(bridge.read_text_with_fallback(fav_path))
        names = [str(n) for n in names if isinstance(n, str)]
    except Exception:
        names = []
    index = bridge.load_photo_index(fav_path.parent / bridge.PHOTO_INDEX_NAME)
    if index:
        names = bridge.remap_favorite_names(names, index)
    lines = sorted(n for n in names
                   if n.endswith(".bin") and "/" not in n and "\\" not in n)
    return ("\n".join(lines) + ("\n" if lines else "")).encode()


def _prune_stale_acks(spool: Path):
    """スプールに実在しないファイルの ack 待ち帳簿を掃除する (v1.33、②)。
    bridge の移行掃除で旧形式名ファイルが消えた分をここで落とす。"""
    for name in list(FEED_STATE["acks"]):
        # v1.37: メモリ保持中のファイルも「実在する」扱いにする
        if not (spool / name).is_file() \
                and not bridge.mem_blob_exists(spool / name):
            FEED_STATE["acks"].pop(name, None)


def feed_list_body(spool: Path, panel: str) -> bytes:
    """指定パネルのファイルだけの /feed/list.txt 本文を作る。
    v1.37: ディスクに書けずメモリ保持中のファイルも一覧に含める。
    v1.38.2: メモリ保持がある名前はディスクのエントリがあっても
    メモリ側のサイズ・mtime で上書きする (内容取得
    fetch_bytes_with_fallback のメモリ優先と意味論を揃える。
    ディスクに書きかけの 0 バイトファイルが残っていても一覧の
    サイズが 0 にならないようにする)。
    v1.38.3: エントリ確定後、先頭から最大 FEED_LIST_MAX 件に
    制限する (並び順は従来どおり mtime 昇順)。"""
    _prune_stale_acks(spool)
    suffix = PANEL_LIST_SUFFIX[panel]
    entries = {}  # 名前 -> (サイズ, mtime)
    for f in spool.glob(f"*{suffix}"):
        st = f.stat()
        entries[f.name] = (st.st_size, st.st_mtime)
    for name, size, mt in bridge.mem_blobs_under(spool):
        if name.endswith(suffix):
            entries[name] = (size, mt)
    lines = [f"{name} {size}" for name, (size, _mt) in
             sorted(entries.items(), key=lambda kv: kv[1][1])]
    lines = lines[:FEED_LIST_MAX]
    return ("\n".join(lines) + ("\n" if lines else "")).encode()


def dv_suffix_for(spool: Path, device_id: str):
    """端末にデバイス別 表示設定の変換系の上書きがあれば変種接尾辞
    (bridge.device_variant_suffix) を返し、無ければ None (v1.32、⑦)。
    判定は bridge 側の解決 (別名キー照合) に揃える。"""
    if not device_id:
        return None
    data_dir = spool.parent
    store = bridge.load_device_settings(
        data_dir / bridge.DEVICE_SETTINGS_NAME)
    if not store:
        return None
    hbs = bridge.load_heartbeats(data_dir / bridge.HEARTBEATS_NAME)
    devices = bridge.load_devices(data_dir / bridge.DEVICES_NAME)
    keys = bridge.device_alias_keys(device_id, hbs, devices)
    _k, ent = bridge.device_settings_match(store, keys)
    values = bridge.device_settings_values(ent)
    if any(k in values for k in bridge.DEVICE_SETTINGS_PARAM_KEYS
           + bridge.DEVICE_SETTINGS_ADJ_KEYS):
        return bridge.device_variant_suffix(device_id)
    return None


def panel_for_device(spool: Path, device_id: str, query: str = "") -> str:
    """端末のパネルを判定する (v1.83)。優先順: クエリ ?panel=、
    ハートビートの現在表示ファイル名の接尾 (_gdep/_gdeb)。
    どちらも無ければ従来互換で gdep073e01。
    /feed/list.txt が gdep 固定だったため gdeb 端末へ誤った
    サイズの変種版が配られた事故 (2026-12-24) への対処。"""
    from urllib.parse import parse_qs
    q = parse_qs(query or "")
    panel = (q.get("panel") or [""])[0]
    if panel in PANEL_LIST_SUFFIX:
        return panel
    if device_id:
        hbs = bridge.load_heartbeats(
            spool.parent / bridge.HEARTBEATS_NAME)
        for rec in hbs.values():
            data = (rec or {}).get("data") or {}
            if str(data.get("device_id") or "") != str(device_id):
                continue
            cur = str(data.get("current") or "")
            for name, suffix in PANEL_LIST_SUFFIX.items():
                stem = suffix[:-4]  # "_gdep" / "_gdeb"
                if cur.endswith(stem + ".bin") or (stem + "_dv") in cur:
                    return name
    return "gdep073e01"


def feed_list_body_dv(spool: Path, panel: str, dv: str) -> bytes:
    """デバイス別変種だけの /feed/list.txt 本文を作る (v1.32、⑦)。
    v1.37: メモリ保持中のファイルも一覧に含める。
    v1.38.2: feed_list_body と同じく、メモリ保持がある名前は
    メモリ側のサイズ・mtime で上書きする。
    v1.38.3: feed_list_body と同じく、先頭から最大 FEED_LIST_MAX
    件に制限する。"""
    _prune_stale_acks(spool)
    suffix = PANEL_LIST_SUFFIX[panel][:-4] + f"_dv{dv}.bin"
    entries = {}  # 名前 -> (サイズ, mtime)
    for f in spool.glob(f"*{suffix}"):
        st = f.stat()
        entries[f.name] = (st.st_size, st.st_mtime)
    for name, size, mt in bridge.mem_blobs_under(spool):
        if name.endswith(suffix):
            entries[name] = (size, mt)
    lines = [f"{name} {size}" for name, (size, _mt) in
             sorted(entries.items(), key=lambda kv: kv[1][1])]
    lines = lines[:FEED_LIST_MAX]
    return ("\n".join(lines) + ("\n" if lines else "")).encode()


def split_multi(value) -> list:
    import re as _re
    if not value:
        return []
    return [s.strip() for s in _re.split(r"[,\n]", str(value)) if s.strip()]


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


def _feed_device_context(spool: Path, device_id: str):
    """フィード要求元の端末情報 (ハートビート名, FW版数, 地域設定)。
    ハートビートの device_id (v2.11+) から引く。"""
    data_dir = spool.parent
    hbs = bridge.load_heartbeats(data_dir / bridge.HEARTBEATS_NAME)
    # v1.27: デバイスIDから同一端末の別名全体を候補にして引く
    keys = bridge.device_alias_keys(
        device_id or "", hbs,
        bridge.load_devices(data_dir / bridge.DEVICES_NAME))
    hb_name = next((k for k in keys if k in hbs), None)
    fw = ""
    if hb_name:
        fw = str(((hbs.get(hb_name) or {}).get("data") or {}).get("fw") or "")
    dev_weather = bridge.load_device_weather(
        data_dir / bridge.DEVICE_WEATHER_NAME)
    ent = bridge.device_weather_entry(dev_weather, keys)
    return hb_name, fw, ent


def feed_bin_bytes(spool: Path, name: str, device_id: str = "") -> bytes:
    """デバイスへ返す bin バイト列。v1.22 でサーバー側の帯合成
    (スプライス) を廃止したため、スプール上の基礎データを帯なしの
    まま返す (FW 版数による出し分けもしない)。帯は /feed/weather/
    の専用経路で別に取得し、端末側で写真の上に合成する。
    v1.37: ディスクに書けずメモリ保持中のファイルも返す。"""
    data = bridge.fetch_bytes_with_fallback(spool / name)
    if data is None:
        raise FileNotFoundError(name)
    return data


def feed_weather_file(spool: Path, key: str, panel: str):
    """デバイス名/ID → その端末の帯ファイル (v1.18天気 / v1.21
    メッセージ)。名前がデバイス別設定に無ければ全体設定の地域で
    作る。帯が不要な設定や予報が取れない場合は None。生成時刻は
    bridge.strip_generated で鮮度 (生成+6時間) を切らさないよう
    進める。メッセージも天気も無いがボードに登録がある場合は、
    期間終了後に端末へ残ったメッセージを消すため無地の帯を返す。
    v1.22: 端末ごとの帯表示が OFF の端末には None を返し、呼び出し
    側でマニフェスト自体を返さない (端末側の鮮度切れで最大6時間
    以内に自動で表示されなくなる)。
    v1.24: 全面モード (band_overlay) で残った帯を消す場合も、無地の
    帯を返すと写真の端が覆われるため None を返す。端末はマニフェスト
    の生成時刻が保管中より新しい場合だけ本体を取得するので、過去の
    生成時刻で消去を届けることはできず、OFF の端末と同じく鮮度
    切れで消える。"""
    data_dir = spool.parent
    try:
        adj = bridge.load_adjust_file(str(data_dir / "adjust.json"), {})
        if not (adj.get("weather") or adj.get("msg_board")):
            return None
        hbs = bridge.load_heartbeats(data_dir / bridge.HEARTBEATS_NAME)
        # v1.27: 問い合わせキー (拠点名 / ハートビート名 / デバイスID /
        # 登録名) から同一端末の別名全体を候補にして照合する。端末が
        # ハートビートURL末尾の名前で問い合わせても、サーバー側の登録が
        # 別名 (旧名やデバイスID) でも同じ帯ファイルにたどり着ける。
        keys = bridge.device_alias_keys(
            key or "", hbs,
            bridge.load_devices(data_dir / bridge.DEVICES_NAME))
        band_devices = bridge.load_band_devices(
            data_dir / bridge.BAND_DEVICES_NAME)
        if not bridge.band_enabled(band_devices, keys):
            return None
        msgs = bridge.load_messages(data_dir / bridge.MESSAGES_NAME)
        msg = (bridge.active_message(msgs, keys)
               if adj.get("msg_board") else None)
        wx = fetched = None
        if (msg is None and adj.get("weather")) or (
                msg is not None and msg.get("merge_weather")
                and adj.get("weather")):
            dev_weather = bridge.load_device_weather(
                data_dir / bridge.DEVICE_WEATHER_NAME)
            ent = bridge.device_weather_entry(dev_weather, keys)
            lat, lon = bridge.device_latlon(
                ent, adj, data_dir / "geocode_cache.json")
            wx, fetched = bridge.current_weather_at(
                lat, lon, data_dir / bridge.WEATHER_LOC_CACHE_NAME,
                max_age=60)  # v1.34: 帯 Pull 時は60秒超のキャッシュを再取得
        blank = (msg is None and wx is None and not adj.get("weather")
                 and adj.get("msg_board") and bool(msgs))
        if blank and adj.get("band_overlay"):
            # 全面モード (v1.24): 無地を返すと写真の端が覆われるため
            # 返さない (鮮度切れで消える。上の docstring 参照)
            return None
        if msg is None and wx is None and not blank:
            # v1.28: 天気が有効なのに予報が取れず帯を返せない場合は
            # サーバーログに残す (端末側は 404 としか分からないため)
            if adj.get("weather"):
                print(f"[feed] weather unavailable ({key}): "
                      "forecast fetch failed and no cache", flush=True)
            return None
        base = int(fetched or 0)
        if msg is not None:
            base = max(base, int(msg["start"]))
        # v1.31: 帯の向きは実配信と同じ解決 (運用設定 > 環境変数)
        ori, rot = bridge.effective_band_orientation(
            bridge.load_ops_settings(data_dir / "ops_settings.json"),
            os.environ.get("ORIENTATION", "landscape"),
            env_int("PORTRAIT_ROTATE", -90))
        # v1.32: デバイス別 表示設定 (帯の位置・背景・スタイル・
        # サイズ・向き) があれば、その端末の実効値で帯を作る (⑦)
        ctx = bridge.device_settings_context(
            bridge.load_device_settings(
                data_dir / bridge.DEVICE_SETTINGS_NAME),
            key or "", hbs,
            bridge.load_devices(data_dir / bridge.DEVICES_NAME),
            adj=adj, fit="blur", orientation=ori, rotate=rot,
            aspect="all", panels=[panel], videos="")
        return bridge.band_file_build(
            panel, ctx["adj"], wx=wx, msg=msg, blank=blank,
            generated=bridge.strip_generated(
                base,
                refresh_sec=bridge.weather_refresh_sec(ctx["adj"])),
            orientation=ctx["orientation"],
            portrait_rotate=ctx["rotate"])
    except Exception as e:
        print(f"[feed] weather file failed ({key}): {e}", flush=True)
        return None


_FEED_DEV_LOCK = threading.Lock()


def note_feed_device(spool: Path, device_id: str):
    """フィードへ来た端末のデバイスIDを feed_devices.json に記録する
    (調整WebUIの「デバイス別 天気の地域」でプル型端末を選べるように)。
    書き込みは新規IDか5分以上空いたときだけ。"""
    if not device_id:
        return
    path = spool.parent / bridge.FEED_DEVICES_NAME
    with _FEED_DEV_LOCK:
        cur = bridge.load_json_file(path, {})
        if not isinstance(cur, dict):
            cur = {}
        prev = cur.get(device_id)
        now = time.time()
        if prev is None or now - float(prev or 0) > 300:
            cur[device_id] = now
            try:
                bridge.atomic_write_text(
                    path, json.dumps(cur, ensure_ascii=False))
            except Exception:
                pass


def make_feed_handler(spool: Path):
    class FeedHandler(BaseHTTPRequestHandler):
        timeout = 30  # v1.35 (S4): 接続の読み取りタイムアウト (秒)

        def _authed(self) -> bool:
            tok = FEED_STATE["token"]
            # v1.36 (S5): fail-closed。トークン未設定 (空) は常に
            # 拒否する。比較は定数時間 (hmac.compare_digest)。
            # v1.36.1 (G2): 最小長 16 文字未満の設定トークンも
            # fail-closed で全拒否する。
            if len(tok) < 16:
                return False
            given = self.headers.get("X-API-Token") or ""
            return hmac.compare_digest(given.encode("utf-8"),
                                       tok.encode("utf-8"))

        def _authed_device(self, device_id=None) -> bool:
            # v1.38 (#6 段階A): 端末向け。マスターに加えて、当該
            # 端末の導出トークン (HMAC-SHA256(マスター, device_id))
            # も受理する。DEVICE_AUTH_DERIVED_ONLY=1 (段階D) の
            # ときはマスター受理を止め、導出のみにする。
            tok = FEED_STATE["token"]
            if len(tok) < 16:
                return False
            given = self.headers.get("X-API-Token") or ""
            if device_id:
                dt = bridge.device_token(tok, str(device_id))
                if dt and hmac.compare_digest(
                        given.encode("utf-8"), dt.encode("utf-8")):
                    return True
            if bridge.derived_only():
                return False
            return self._authed()

        def _send(self, code: int, body: bytes, ctype: str = "text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # v1.40.9: 端末側の切断は静かに終える

        def do_GET(self):
            path = urlparse(self.path).path
            # v1.38 (#6 段階A): 端末を特定してから端末向け認証を
            # 行う。/devcfg/<id>.json はパス内の id が確実。
            # それ以外は X-Device-Id ヘッダ (無ければマスターのみ)。
            dev_id = self.headers.get("X-Device-Id") or ""
            if path.startswith("/devcfg/") and path.endswith(".json"):
                dev_id = unquote(
                    path[len("/devcfg/"):-len(".json")]) or dev_id
            if not self._authed_device(dev_id):
                self._send(403, b"forbidden")
                return
            note_feed_device(spool, self.headers.get("X-Device-Id") or "")
            if path.startswith("/feed/weather/"):
                # 天気ファイルの専用経路 (v1.18)。list.txt には含めない
                # (旧ファームが写真と誤認しないため)。名前が不明なら
                # 全体設定の地域の天気ファイルを返す
                FEED_STATE["last_contact"] = time.time()
                rest = path[len("/feed/weather/"):]
                q = parse_qs(urlparse(self.path).query)
                panel = (q.get("panel") or ["gdep073e01"])[0]
                if panel not in PANEL_LIST_SUFFIX:
                    panel = "gdep073e01"
                if rest.endswith(".json"):
                    raw_key, kind = rest[:-len(".json")], "json"
                elif rest.endswith(".bin"):
                    raw_key, kind = rest[:-len(".bin")], "bin"
                else:
                    self._send(404, b"not found")
                    return
                # v1.27: パーセント符号化 (FW v2.18) と生UTF-8 (旧FW) の
                # どちらの名前でも復号して照合する
                key = bridge.decode_path_name(raw_key)
                if not key or "/" in key or "\\" in key:
                    self._send(404, b"not found")
                    return
                wfile = feed_weather_file(spool, key, panel)
                if wfile is None:
                    self._send(404, b"no weather")
                    return
                if kind == "json":
                    info = bridge.weather_file_parse(wfile)
                    _adj = bridge.load_adjust_file(
                        str(spool.parent / "adjust.json"), {})
                    manifest = {
                        "version": bridge.WEATHER_FILE_VERSION,
                        "panel": info["panel"], "pos": info["pos"],
                        "height": info["height"],
                        "rowbytes": info["rowbytes"],
                        "generated": info["generated"],
                        # v1.30: 予報の有効期限 (時間)。FW v2.21+ は
                        # 鮮度判定をこの値に従わせる
                        "valid_hours": bridge.weather_valid_hours(_adj),
                        "size": len(wfile),
                        "md5": hashlib.md5(wfile).hexdigest(),
                    }
                    self._send(200, json.dumps(manifest, separators=(",", ":")).encode(),
                               "application/json")
                else:
                    self._send(200, wfile, "application/octet-stream")
                return
            if path == "/feed/list.txt":
                # v1.83: 端末のパネルを判定して返す (従来は gdep 固定で
                # gdeb 端末へ誤サイズが配られた)。判定できない端末は
                # 従来互換で gdep。サフィックス無しの旧ファイルは出さない。
                # v1.32: 表示設定の上書きがある端末には変種の一覧を返す (⑦)
                FEED_STATE["last_contact"] = time.time()
                dev = self.headers.get("X-Device-Id") or ""
                panel = panel_for_device(
                    spool, dev, urlparse(self.path).query)
                dv = dv_suffix_for(spool, dev)
                if dv:
                    self._send(200, feed_list_body_dv(spool, panel, dv))
                else:
                    self._send(200, feed_list_body(spool, panel))
                return
            if path == "/feed/favorites.txt":
                # お気に入り同期 (v1.12)。favorites.json はデータ置き場の直下
                # (スプールの親) にある。ファイルが無ければ空の一覧を返す。
                FEED_STATE["last_contact"] = time.time()
                self._send(200, favorites_txt_body(spool.parent / "favorites.json"))
                return
            if path.startswith("/feed/") and path.endswith("/list.txt"):
                panel = path[len("/feed/"):-len("/list.txt")]
                if panel in PANEL_LIST_SUFFIX:
                    FEED_STATE["last_contact"] = time.time()
                    # v1.32: 表示設定の上書きがある端末には変種の一覧 (⑦)
                    dv = dv_suffix_for(
                        spool, self.headers.get("X-Device-Id") or "")
                    if dv:
                        self._send(200, feed_list_body_dv(spool, panel, dv))
                    else:
                        self._send(200, feed_list_body(spool, panel))
                    return
            if path.startswith("/devcfg/") and path.endswith(".json"):
                # 遠隔設定配信 (v1.29)。予約が無い端末には 404 を返し、
                # 端末は「新しい設定なし」として無視する。
                dev_id = unquote(path[len("/devcfg/"):-len(".json")])
                if dev_id and "/" not in dev_id and "\\" not in dev_id:
                    FEED_STATE["last_contact"] = time.time()
                    with bridge.DEVCFG_LOCK:
                        cfgs = bridge.load_device_configs(
                            spool.parent / bridge.DEVCFG_NAME)
                    entry = cfgs.get(dev_id)
                    if entry and int(entry.get("version") or 0) > 0:
                        # v1.32: サーバー側のデバイス別設定の写し (srv)
                        # も併せて返す (⑧)
                        srv = bridge.srv_payload(
                            bridge.load_device_settings(
                                spool.parent / bridge.DEVICE_SETTINGS_NAME),
                            dev_id,
                            bridge.load_heartbeats(
                                spool.parent / bridge.HEARTBEATS_NAME),
                            bridge.load_devices(
                                spool.parent / bridge.DEVICES_NAME))
                        self._send(200, bridge.devcfg_body(entry, srv=srv),
                                   "application/json")
                        return
                self._send(404, b"not found")
                return
            if path.startswith("/cert/") and path.endswith(".json"):
                # 証明書自動更新 (v1.39)。端末が次の行動を取りに来る。
                # ジョブが無い/待機中でない端末には 404。
                dev_id = unquote(path[len("/cert/"):-len(".json")])
                if dev_id and "/" not in dev_id and "\\" not in dev_id:
                    if not self._authed_device(dev_id):
                        self._send(403, b"forbidden")
                        return
                    FEED_STATE["last_contact"] = time.time()
                    pub = bridge.cert_public(spool.parent, dev_id)
                    if pub is not None:
                        # 端末の簡易 JSON 読み (jsonStrField) は
                        # "key":"value" (空白なし) 前提のため compact 必須
                        self._send(200, json.dumps(
                            pub, separators=(",", ":")).encode("utf-8"),
                                   "application/json")
                        return
                self._send(404, b"not found")
                return
            if path.startswith("/feed/"):
                name = unquote(path[len("/feed/"):])
                target = spool / name
                # v1.37: メモリ保持中のファイルも配信対象にする
                if name and "/" not in name and "\\" not in name and target.suffix == ".bin" and (target.is_file() or bridge.mem_blob_exists(target)):
                    FEED_STATE["last_contact"] = time.time()
                    self._send(200, feed_bin_bytes(
                        spool, name, self.headers.get("X-Device-Id") or ""),
                        "application/octet-stream")
                    # v1.44: 通信履歴 (プル取得)
                    bridge.comms_record(
                        spool.parent,
                        self.headers.get("X-Device-Id") or "unknown",
                        "pull", True, name)
                    return
            self._send(404, b"not found")

        def do_POST(self):
            path = urlparse(self.path).path
            if path == "/devcfg_ack":
                # 遠隔設定の適用結果 (v1.29)。device_configs.json の
                # applied_* に記録し、調整WebUIの画面で確認できる。
                # v1.38 (#6 段階A): 認証は本文の device_id で特定
                # する端末向け (マスターまたは当該端末の導出)。
                # そのため認証より先に本文を読む。
                length = int(self.headers.get("Content-Length", 0))
                if length > 4096:  # v1.35 (S4): 本文の上限
                    self._send(413, b"too large")
                    return
                try:
                    req = json.loads(self.rfile.read(length) or b"{}")
                except Exception:
                    self._send(400, b"bad json")
                    return
                dev_id = str(req.get("device_id") or "")
                if not dev_id or "/" in dev_id or "\\" in dev_id:
                    self._send(400, b"bad device_id")
                    return
                if not self._authed_device(dev_id):
                    self._send(403, b"forbidden")
                    return
                note_feed_device(
                    spool, self.headers.get("X-Device-Id") or "")
                FEED_STATE["last_contact"] = time.time()
                cpath = spool.parent / bridge.DEVCFG_NAME
                with bridge.DEVCFG_LOCK:
                    cfgs = bridge.load_device_configs(cpath)
                    entry = cfgs.get(dev_id) or {"version": 0, "config": {}}
                    entry["applied_version"] = int(req.get("version") or 0)
                    entry["applied_status"] = str(req.get("status") or "")[:40]
                    entry["applied_detail"] = str(req.get("detail") or "")[:200]
                    entry["applied_at"] = time.time()
                    cfgs[dev_id] = entry
                    bridge.save_device_configs(cpath, cfgs)
                print(f"[devcfg] ack {dev_id}: v{entry['applied_version']} "
                      f"{entry['applied_status']}", flush=True)
                self._send(200, b'{"ok":true}', "application/json")
                return
            if path == "/cert_ack":
                # 証明書自動更新の端末応答 (v1.39)。認証は本文の
                # device_id で特定する (devcfg_ack と同じ方式)。
                length = int(self.headers.get("Content-Length", 0))
                if length > 16384:
                    self._send(413, b"too large")
                    return
                try:
                    req = json.loads(self.rfile.read(length) or b"{}")
                except Exception:
                    self._send(400, b"bad json")
                    return
                dev_id = str(req.get("device_id") or "")
                if not dev_id or "/" in dev_id or "\\" in dev_id:
                    self._send(400, b"bad device_id")
                    return
                if not self._authed_device(dev_id):
                    self._send(403, b"forbidden")
                    return
                FEED_STATE["last_contact"] = time.time()
                res = bridge.cert_handle_ack(spool.parent, dev_id, req)
                self._send(200, json.dumps(
                    res, separators=(",", ":")).encode("utf-8"),
                           "application/json")
                return
            if path == "/cert_request":
                # 証明書の手動取得リクエスト (v1.40.6、FW v2.75)。
                # 認証は /cert_ack と同じ (本文の device_id + トークン)。
                length = int(self.headers.get("Content-Length", 0))
                if length > 4096:
                    self._send(413, b"too large")
                    return
                try:
                    req = json.loads(self.rfile.read(length) or b"{}")
                except Exception:
                    self._send(400, b"bad json")
                    return
                dev_id = str(req.get("device_id") or "")
                if not dev_id or "/" in dev_id or "\\" in dev_id:
                    self._send(400, b"bad device_id")
                    return
                if not self._authed_device(dev_id):
                    self._send(403, b"forbidden")
                    return
                FEED_STATE["last_contact"] = time.time()
                res = bridge.cert_request_job(spool.parent, dev_id)
                self._send(200, json.dumps(
                    res, separators=(",", ":")).encode("utf-8"),
                           "application/json")
                return
            # v1.38 (#6 段階A): それ以外の POST は X-Device-Id で
            # 特定する端末向け認証 (ヘッダが無ければマスターのみ)。
            if not self._authed_device(
                    self.headers.get("X-Device-Id") or ""):
                self._send(403, b"forbidden")
                return
            note_feed_device(spool, self.headers.get("X-Device-Id") or "")
            if path == "/feed/ack":
                length = int(self.headers.get("Content-Length", 0))
                if length > 4096:  # v1.35 (S4): 本文の上限 (ファイル名のみ)
                    self._send(413, b"too large")
                    return
                name = self.rfile.read(length).decode("utf-8", "replace").strip()
                target = spool / name
                # v1.37: メモリ保持中のファイルへの ack も受け付ける
                if name and "/" not in name and "\\" not in name and (target.is_file() or bridge.mem_blob_exists(target)):
                    FEED_STATE["last_contact"] = time.time()
                    dev = self.headers.get("X-Device-Id") or "unknown"
                    # 期待台数はファイルのパネル別に数える (gdeb は専用設定)
                    # v1.32: デバイス別変種は対象端末しか取得しないため
                    # 期待台数は 1 (⑦)
                    if is_variant_bin(name):
                        expected = 1
                    elif panel_of_bin(name) == "gdeb0709e01":
                        expected = FEED_STATE["expected_gdeb"]
                    else:
                        expected = FEED_STATE["expected"]
                    got = FEED_STATE["acks"].setdefault(name, set())
                    got.add(dev)
                    if len(got) < expected:
                        print(f"[feed] ack: {name} from {dev} ({len(got)}/{expected})", flush=True)
                        self._send(200, b"ok")
                        return
                    FEED_STATE["acks"].pop(name, None)
                    # v1.37: メモリ保持分も破棄する (ディスクに無い場合あり)
                    bridge.mem_blob_drop(target)
                    try:
                        target.unlink()
                    except OSError:
                        pass
                    preview = spool / (name[:-4] + "_preview.png")
                    if preview.is_file():
                        preview.unlink()
                    print(f"[feed] ack: {name} (removed)", flush=True)
                    # v1.44: 通信履歴 (プル表示 ack がそろい配信完了)
                    bridge.comms_record(spool.parent, dev, "pull_ack",
                                        True, name)
                    self._send(200, b"ok")
                    return
                self._send(404, b"unknown file")
                return
            self._send(404, b"not found")

        def log_message(self, *args):
            pass

    return FeedHandler


def start_feed_server(spool: Path, port: int, token: str,
                      ssl_context=None):
    spool.mkdir(parents=True, exist_ok=True)
    FEED_STATE["token"] = token or ""
    FEED_STATE["last_contact"] = time.time()
    class _FeedServer(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, request, client_address):
            # v1.40.9: 切断済みソケット由来の例外はトレースバックを出さない
            exc = sys.exc_info()[1]
            if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
                return
            super().handle_error(request, client_address)

    server = _FeedServer(("0.0.0.0", port), make_feed_handler(spool))
    if ssl_context is not None:
        server.socket = ssl_context.wrap_socket(server.socket,
                                                server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"[feed] serving {spool} on port {port} "
          f"({'https' if ssl_context is not None else 'http'}, "
          f"auth {'on' if token else 'OFF (fail-closed: 全拒否)'})",
          flush=True)
    return server


def start_front_proxy(public_port: int, feed_port: int, adjust_port: int,
                      ssl_context=None):
    """v1.63: 公開ポートが1つしかない環境向けの振り分け中継。
    /feed/* と /cert 系はフィードサーバーへ、それ以外は調整WebUIへ
    中継する。既存の2サーバーには手を入れない。端末・ブラウザとも
    宛先はこのポート1つでよい (plurl / hburl / otaurl を同じ
    ベースにできる)。"""
    import http.client
    hop = {"connection", "keep-alive", "proxy-connection", "te",
           "trailer", "trailers", "transfer-encoding", "upgrade",
           "proxy-authenticate", "proxy-authorization", "host"}

    mem_import_max_bytes = 48 * 1024 * 1024
    mem_import_gate = threading.BoundedSemaphore(1)
    class FrontHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _reject_mem_import(self, status, error, extra_headers=None):
            # 本文を読まずに拒否する場合は、残り本文を次リクエストと
            # 誤認しないよう接続を閉じる。
            self.close_connection = True
            body = json.dumps({"error": error}).encode("utf-8")
            try:
                self.send_response(status)
                self.send_header("Content-Type",
                                 "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                for key, value in (extra_headers or {}).items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(body)
            except Exception:
                pass

        def _dispatch(self):
            path = self.path or "/"
            bare = path.split("?", 1)[0]
            is_mem_import = (self.command == "POST"
                             and bare == "/api/mem/import")
            mem_import_acquired = False
            conn = None
            to_feed = (bare.startswith("/feed/")
                       or bare.startswith("/cert/")
                       or bare.startswith("/devcfg/")
                       or bare in ("/cert_ack", "/cert_request",
                                   "/devcfg_ack"))
            target = feed_port if to_feed else adjust_port
            if is_mem_import:
                # バックエンドと同じ48MiB上限を本文読込前に適用する。
                # Content-Lengthの重複・欠落・不正値やchunked本文は拒否。
                lengths = self.headers.get_all("Content-Length") or []
                if len(lengths) != 1:
                    return self._reject_mem_import(400,
                                                   "bad_content_length")
                raw_length = lengths[0].strip()
                if not re.fullmatch(r"[0-9]+", raw_length):
                    return self._reject_mem_import(400,
                                                   "bad_content_length")
                try:
                    length = int(raw_length)
                except ValueError:
                    return self._reject_mem_import(400,
                                                   "bad_content_length")
                if self.headers.get("Transfer-Encoding"):
                    return self._reject_mem_import(
                        400, "unsupported_transfer_encoding")
                if length > mem_import_max_bytes:
                    return self._reject_mem_import(413, "body_too_large")
                if not mem_import_gate.acquire(blocking=False):
                    return self._reject_mem_import(
                        503, "restore_busy", {"Retry-After": "10"})
                mem_import_acquired = True
            else:
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except Exception:
                    length = 0
            try:
                body = self.rfile.read(length) if length > 0 else None
                if is_mem_import and len(body or b"") != length:
                    return self._reject_mem_import(400, "incomplete_body")
                fwd = {"x-forwarded-for", "x-forwarded-proto",
                       "x-forwarded-host"}
                headers = {k: v for k, v in self.headers.items()
                           if k.lower() not in hop and k.lower() not in fwd}
                headers["Host"] = f"127.0.0.1:{target}"
                headers["Connection"] = "close"
                # v1.65: 送信元情報を後段へ引き継ぐ (この中継を通すと
                # 後段からは送信元が 127.0.0.1 に見えてしまうため)。
                # X-Forwarded-For は既存の連鎖があれば末尾へ足す。
                client_ip = (self.client_address[0]
                             if self.client_address else "")
                prior = self.headers.get("X-Forwarded-For")
                if client_ip:
                    headers["X-Forwarded-For"] = (
                        f"{prior}, {client_ip}" if prior else client_ip)
                headers["X-Forwarded-Proto"] = (
                    "https" if ssl_context is not None else "http")
                orig_host = self.headers.get("Host")
                if orig_host:
                    headers["X-Forwarded-Host"] = orig_host
                if ssl_context is not None:
                    # v1.63.1: TLS 有効時は内部の2サーバーも HTTPS で
                    # 待ち受けるため、中継も HTTPS でつなぐ (相手は
                    # ローカルホストで証明書は自前の運用証明書のため
                    # ここでは検証しない)
                    import ssl as _ssl
                    conn = http.client.HTTPSConnection(
                        "127.0.0.1", target, timeout=180,
                        context=_ssl._create_unverified_context())
                else:
                    conn = http.client.HTTPConnection("127.0.0.1", target,
                                                      timeout=180)
                conn.request(self.command, path, body=body,
                             headers=headers)
                resp = conn.getresponse()
                data = resp.read()
                self.send_response(resp.status, resp.reason)
                for k, v in resp.getheaders():
                    if k.lower() in hop or k.lower() == "content-length":
                        continue
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if self.command != "HEAD" and data:
                    self.wfile.write(data)
            except Exception as e:
                try:
                    msg = f"proxy error: {e}".encode()
                    self.send_response(502)
                    self.send_header("Content-Type",
                                     "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(msg)))
                    self.end_headers()
                    self.wfile.write(msg)
                except Exception:
                    pass
            finally:
                try:
                    if conn is not None:
                        conn.close()
                finally:
                    if mem_import_acquired:
                        mem_import_gate.release()

        do_GET = _dispatch
        do_POST = _dispatch
        do_PUT = _dispatch
        do_DELETE = _dispatch
        do_HEAD = _dispatch

        def log_message(self, *a):
            pass

    class _FrontServer(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, request, client_address):
            exc = sys.exc_info()[1]
            if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
                return
            super().handle_error(request, client_address)

    server = _FrontServer(("0.0.0.0", public_port), FrontHandler)
    if ssl_context is not None:
        server.socket = ssl_context.wrap_socket(server.socket,
                                                server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"[front] single-port proxy on {public_port} "
          f"(feed -> {feed_port}, ui -> {adjust_port})", flush=True)
    return server


def webhook_notify(message: str):
    url = os.environ.get("ALERT_WEBHOOK_URL", "").strip()
    if not url:
        print(f"[alert] {message}", flush=True)
        return
    try:
        requests.post(url, json={"content": message}, timeout=15)
        print(f"[alert] webhook notified: {message}", flush=True)
    except Exception as e:
        print(f"[alert] webhook failed: {e} ({message})", flush=True)


def monitor_loop(interval_min: int, ops_path=None):
    """ESP32が長く取りに来なければ通知する (pull前提の死活監視)。

    v1.19: 運用設定 (ops_settings.json) の alert_after_failures が
    あればそちらを優先し、チェックのたびに読み直す (再起動なしで
    反映)。0 で通知無効、N なら上限超過のチェックが N 回連続して
    から通知する。未設定時の基本値は env の ALERT_AFTER_FAILURES
    (既定 1 = 従来どおり上限超過の最初のチェックで通知)。
    通知先は ALERT_WEBHOOK_URL のまま (alert_notify_service は
    HAアドオン用の項目で、単体版では判定に使わない)。"""
    base_threshold = env_int("ALERT_AFTER_FAILURES", 1)
    limit_min = max(180.0, interval_min * 3.0)
    alerted = False
    over = 0
    while True:
        time.sleep(120)
        ops = bridge.load_ops_settings(ops_path) if ops_path else {}
        threshold = ops.get("alert_after_failures", base_threshold)
        if threshold <= 0:
            over = 0
            alerted = False
            continue
        # v1.56: GAS 経由のアクセスも生存に数える (GAS ミラーが
        # gas_feed_contact.json に最終アクセス時刻を残す)
        last_contact = FEED_STATE["last_contact"]
        if ops_path:
            try:
                _cj = json.loads(bridge.read_text_with_fallback(
                    ops_path.parent / bridge.GAS_CONTACT_NAME))
                last_contact = max(last_contact,
                                   float(_cj.get("ts") or 0))
            except Exception:
                pass
        silent_min = (time.time() - last_contact) / 60.0
        if silent_min > limit_min:
            over += 1
            if over >= threshold and not alerted:
                webhook_notify(
                    f"⚠️ バックアップフィード: ESP32から {silent_min:.0f} 分アクセスがありません"
                    f" (上限 {limit_min:.0f} 分)。フレーム側の電源/Wi-Fi/URL設定を確認してください。")
                alerted = True
        else:
            over = 0
            if alerted:
                webhook_notify("✅ バックアップフィード: ESP32からのアクセスが回復しました")
                alerted = False


def env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "") or default)
    except ValueError:
        return default


def cert_loop(data_dir: Path):
    """証明書自動更新の定期駆動 (v1.39)。ACME_ENABLED=1 のときだけ
    bridge.cert_tick がジョブを作る。それ以外は静かに回り続ける。"""
    while True:
        try:
            bridge.cert_tick(data_dir)
        except Exception as e:
            print(f"[cert] tick error: {e}", flush=True)
        time.sleep(600)


def hb_alert_loop(data_dir: Path):
    """ハートビート途絶アラート (v1.29)。heartbeats.json の最終受信が
    HB_ALERT_HOURS (既定26時間) を超えた端末を1回だけ Webhook 通知
    する。新しい受信があればリセットし、再び途絶したら改めて通知
    する。0以下で無効。"""
    hours = env_float("HB_ALERT_HOURS", 26.0)
    if hours <= 0:
        print("[hb-alert] disabled (HB_ALERT_HOURS<=0)", flush=True)
        return
    alerted = {}  # 名前 -> 通知した時点の最終受信epoch
    while True:
        time.sleep(120)
        try:
            hbs = bridge.load_heartbeats(data_dir / bridge.HEARTBEATS_NAME)
            now = time.time()
            stale = dict(bridge.hb_stale_devices(hbs, now, hours))
            for name, at in stale.items():
                if alerted.get(name) == at:
                    continue
                alerted[name] = at
                silent_h = (now - at) / 3600.0
                webhook_notify(
                    f"⚠️ 電子ペーパーフレーム ハートビート途絶: {name} から "
                    f"{silent_h:.0f} 時間届いていません (しきい値 {hours:.0f} 時間)。"
                    "電源・Wi-Fiを確認してください。")
            for name in list(alerted):
                if name not in stale:
                    del alerted[name]
        except Exception as e:
            print(f"[hb-alert] check failed: {e}", flush=True)


def _load_dotenv() -> None:
    """v1.63: スクリプトと同じ場所に .env があれば読み込む。
    すでに環境にある値は上書きしない (プラットフォームが環境変数で
    渡す構成では無動作)。Pterodactyl のような、任意の環境変数を
    設定できない実行環境でも .env だけで構成できるようにする。"""
    p = Path(__file__).with_name(".env")
    try:
        if not p.is_file():
            return
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v
    except Exception:
        pass


# ============================================================
# v1.64: セルフケア (DuckDNS の向き先維持 + 自分の証明書の自動更新)
# DUCKDNS_TOKEN と DUCKDNS_SUBDOMAIN が設定されたときだけ動く。
# - DUCKDNS_NODE_HOST があれば、そのホストの実IPに
#   <sub>.duckdns.org の A レコードを追随させる (ノード移転対策)
# - SELFCERT_DOMAIN があれば、TLS_CERT の証明書の残り日数を見て、
#   しきい値以下で ACME (DNS-01) により自動更新し、自分を再実行する
# ============================================================
_ORIG_ARGV = sys.argv[:]


def _sc_log(msg):
    print(f"[selfcare] {msg}", flush=True)


def _der_len(n):
    if n < 128:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def _der(tag, content):
    return bytes([tag]) + _der_len(len(content)) + content


def _der_int(raw):
    b = raw.lstrip(b"\x00") or b"\x00"
    if b[0] & 0x80:
        b = b"\x00" + b
    return _der(0x02, b)


def _der_oid(arcs):
    out = bytearray([40 * arcs[0] + arcs[1]])
    for a in arcs[2:]:
        chunk = [a & 0x7F]
        a >>= 7
        while a:
            chunk.append(0x80 | (a & 0x7F))
            a >>= 7
        out.extend(reversed(chunk))
    return _der(0x06, bytes(out))


def _ec_sec1_pem(key):
    import base64 as _b64
    x, y = key.pub
    pub = b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")
    der = _der(0x30, _der_int((1).to_bytes(1, "big"))
               + _der(0x04, key.d.to_bytes(32, "big"))
               + _der(0xA0, _der_oid([1, 2, 840, 10045, 3, 1, 7]))
               + _der(0xA1, _der(0x03, b"\x00" + pub)))
    body = _b64.encodebytes(der).decode("ascii")
    return ("-----BEGIN EC PRIVATE KEY-----\n" + body
            + "-----END EC PRIVATE KEY-----\n")


def _build_csr_der(key, domain):
    """P-256 鍵と SAN (DNS:domain) から PKCS#10 CSR (DER) を作る。"""
    x, y = key.pub
    pub = b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")
    name = _der(0x30, _der(0x31, _der(0x30,
                _der_oid([2, 5, 4, 3])
                + _der(0x0C, domain.encode("utf-8")))))
    spki = _der(0x30, _der(0x30, _der_oid([1, 2, 840, 10045, 2, 1])
                           + _der_oid([1, 2, 840, 10045, 3, 1, 7]))
                + _der(0x03, b"\x00" + pub))
    san = _der(0x30, _der(0x82, domain.encode("ascii")))
    ext = _der(0x30, _der_oid([2, 5, 29, 17]) + _der(0x04, san))
    attr = _der(0x30, _der_oid([1, 2, 840, 113549, 1, 9, 14])
                + _der(0x31, _der(0x30, ext)))
    tbs = _der(0x30, _der_int(b"\x00") + name + spki + _der(0xA0, attr))
    sig = key.sign_sha256(tbs)
    sig_der = _der(0x30, _der_int(sig[:32]) + _der_int(sig[32:]))
    return _der(0x30, tbs
                + _der(0x30, _der_oid([1, 2, 840, 10045, 4, 3, 2]))
                + _der(0x03, b"\x00" + sig_der))


def _cert_not_after(path):
    """証明書ファイルの有効期限 (epoch秒)。読めなければ None。"""
    try:
        import ssl as _s
        info = _s._ssl._test_decode_cert(str(path))
        return _s.cert_time_to_seconds(info["notAfter"])
    except Exception:
        pass
    try:
        import subprocess as _sp
        r = _sp.run(["openssl", "x509", "-in", str(path), "-noout",
                     "-enddate"], capture_output=True, text=True,
                    timeout=15)
        if r.returncode == 0 and "=" in r.stdout:
            import ssl as _s
            return _s.cert_time_to_seconds(r.stdout.split("=", 1)[1]
                                           .strip())
    except Exception:
        pass
    return None


def _resolve_a(host):
    import socket as _sock
    try:
        infos = _sock.getaddrinfo(host, None, _sock.AF_INET,
                                  _sock.SOCK_STREAM)
        return infos[0][4][0] if infos else None
    except Exception:
        return None


def _duckdns_api(token, sub, ip=None, txt=None):
    params = {"domains": sub, "token": token}
    if ip is not None:
        params["ip"] = ip
    if txt is not None:
        params["txt"] = txt
    r = requests.get("https://www.duckdns.org/update", params=params,
                     timeout=20)
    return r.text.strip()


def _wait_txt(domain, expect, timeout_sec=180):
    """_acme-challenge の TXT が伝播するのを DoH で見届ける。"""
    name = f"_acme-challenge.{domain}"
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            r = requests.get("https://dns.google/resolve",
                             params={"name": name, "type": "TXT"},
                             timeout=15)
            for ans in (r.json().get("Answer") or []):
                if expect in str(ans.get("data", "")):
                    return True
        except Exception:
            pass
        time.sleep(10)
    return False


def _activate_cert_pair(link_path, target):
    """link_path を target へのシンボリックリンクに原子的に
    切り替える (v1.72)。一時リンクを作ってから os.replace する
    ため、切替前の実体が途中で消えることはない。"""
    tmp = link_path.with_name(link_path.name + ".linktmp")
    try:
        tmp.unlink()
    except FileNotFoundError:
        pass
    os.symlink(str(target), str(tmp))
    os.replace(str(tmp), str(link_path))


def _prune_cert_pairs(pairs_dir, keep_prev=2):
    """世代整理 (v1.72.4): ポインタ (current) の指す有効世代は
    常に残し、それ以外の世代は新しい順に keep_prev 世代だけ
    残す (合計は最大で有効世代 + keep_prev 世代)。"""
    import shutil
    try:
        dirs = [d for d in pairs_dir.iterdir()
                if d.is_dir() and not d.is_symlink()]
    except Exception:
        return
    active = None
    current = pairs_dir / "current"
    try:
        if current.is_symlink():
            active = Path(os.path.realpath(current)).name
    except Exception:
        active = None
    others = [d for d in dirs if d.name != active]
    others.sort(key=lambda d: d.stat().st_mtime, reverse=True)
    failed = []
    deleted = 0
    for d in others[keep_prev:]:
        try:
            shutil.rmtree(d)
            deleted += 1
        except Exception as e:
            # v1.72.6: 削除失敗を握りつぶさず記録し、次回更新時と
            # 起動時の整理で再試行する (有効ペアには触れない)。
            failed.append(d.name)
            print(f"[selfcert] 世代削除に失敗しました: {d.name}: {e}",
                  flush=True)
    if failed:
        print(f"[selfcert] 世代整理: {len(failed)} 件の削除に失敗し、"
              f"保持世代数は {len(dirs) - deleted} です。"
              f"次回更新時と起動時に再試行します", flush=True)


def _selfcert_effective(data_dir, cert, key):
    """有効な証明書ペアの実経路を返す (v1.72.1)。世代ポインタ
    (selfcert_pairs/current) があればその配下のペアを、無ければ
    環境変数で指定された経路をそのまま返す。"""
    link = Path(data_dir) / "selfcert_pairs" / "current"
    try:
        if link.is_symlink() or link.is_dir():
            return (str(link / "fullchain.pem"), str(link / "key.pem"))
    except Exception:
        pass
    return (cert, key)


def _selfcert_renew(cfg, data_dir, state):
    """ACME (DNS-01) で TLS_CERT/TLS_KEY を更新する。成功で True。"""
    import acme_client
    domain = cfg["selfcert_domain"]
    acct_path = Path(cfg["acct_file"])
    acct_text = None
    if acct_path.is_file():
        acct_text = acct_path.read_text(encoding="utf-8")
    client = acme_client.AcmeClient(acme_client.LE_PROD, acct_text)
    if client.find_account() is None:
        client.ensure_account()
    if acct_text is None:
        acct_path.write_text(client.account_key_pem(), encoding="utf-8")
        try:
            os.chmod(acct_path, 0o600)
        except Exception:
            pass
    cert_key = acme_client._EcKey.generate()
    csr_der = _build_csr_der(cert_key, domain)
    order = client.new_order(domain)
    ch = client.dns01_challenge(order)
    if not ch.get("already_valid"):
        res = _duckdns_api(cfg["token"], cfg["sub"], txt=ch["txt_value"])
        if not res.startswith("OK"):
            raise RuntimeError(
                f"DuckDNS の TXT 設定が拒否されました: {res}")
        if not _wait_txt(domain, ch["txt_value"]):
            raise RuntimeError("DNS TXT の伝播がタイムアウトしました")
    client.respond_and_validate(ch["challenge_url"], ch["authz_url"])
    order = client.finalize(order, csr_der)
    fullchain = client.download_fullchain(order)
    cert_path = Path(cfg["tls_cert"])
    key_path = Path(cfg["tls_key"])
    # v1.72: 新ペアは世代フォルダへ別名で保存し、ペアの一致と
    # 期限を検査してから、有効セットをシンボリックリンクの
    # 張り替えで切り替える。前の有効ペアは世代フォルダに残る。
    import shutil
    pairs_dir = Path(data_dir) / "selfcert_pairs"
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    pair_dir = pairs_dir / stamp
    pair_dir.mkdir(parents=True, exist_ok=True)
    new_c = pair_dir / "fullchain.pem"
    new_k = pair_dir / "key.pem"
    new_c.write_text(fullchain, encoding="utf-8")
    new_k.write_text(_ec_sec1_pem(cert_key), encoding="utf-8")
    try:
        os.chmod(new_k, 0o600)
    except Exception:
        pass
    # 切替前に、新しいペアが読めて期限が十分先であることを確認
    import ssl as _s
    ctx = _s.SSLContext(_s.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(str(new_c), str(new_k))
    na = _cert_not_after(new_c)
    if na is None or na < time.time() + 60 * 86400:
        raise RuntimeError("new certificate expiry check failed")
    # v1.72.1: 有効世代はポインタ (current) 1つで指す。切替は
    # このリンクの原子的な張り替えだけで行うため、証明書と鍵が
    # 食い違う状態にはならない。初回は現行ペアを世代として
    # 取り込み、ポインタをそちらへ向けてから切り替える。
    link = pairs_dir / "current"
    if not (link.is_symlink() or link.is_dir()):
        prev_dir = pairs_dir / (stamp + "-prev")
        prev_dir.mkdir(parents=True, exist_ok=True)
        if cert_path.is_file():
            shutil.copyfile(cert_path, prev_dir / "fullchain.pem")
        if key_path.is_file():
            shutil.copyfile(key_path, prev_dir / "key.pem")
            try:
                os.chmod(prev_dir / "key.pem", 0o600)
            except Exception:
                pass
        _activate_cert_pair(link, prev_dir)
    _activate_cert_pair(link, pair_dir)
    # 切替後の実経路 (ポインタ経由) でもペアが読めることを確認
    ctx2 = _s.SSLContext(_s.PROTOCOL_TLS_SERVER)
    ctx2.load_cert_chain(str(link / "fullchain.pem"),
                         str(link / "key.pem"))
    state["pair_dir"] = pair_dir.name
    _prune_cert_pairs(pairs_dir)
    try:
        _duckdns_api(cfg["token"], cfg["sub"], txt="")
    except Exception:
        pass
    state["last_success"] = time.time()
    _sc_log(f"証明書を更新しました (新しい期限: "
            f"{time.strftime('%Y-%m-%d', time.gmtime(na))} UTC)")
    return True


def _selfcare_loop(data_dir):
    token = os.environ.get("DUCKDNS_TOKEN", "").strip()
    sub = os.environ.get("DUCKDNS_SUBDOMAIN", "").strip()
    if not token or not sub:
        return
    cfg = {
        "token": token, "sub": sub,
        "node_host": os.environ.get("DUCKDNS_NODE_HOST", "").strip(),
        "selfcert_domain": os.environ.get("SELFCERT_DOMAIN", "").strip(),
        "tls_cert": os.environ.get("TLS_CERT", "").strip(),
        "tls_key": os.environ.get("TLS_KEY", "").strip(),
        "renew_days": env_int("SELFCERT_RENEW_DAYS", 30),
        "acct_file": os.environ.get(
            "SELFCERT_ACCOUNT_FILE",
            str(Path(data_dir) / "selfcert_account.json")),
    }
    state_path = Path(data_dir) / "selfcert_state.json"
    state = {}
    try:
        if state_path.is_file():
            state = json.loads(state_path.read_text(encoding="utf-8"))
    except Exception:
        state = {}
    _sc_log(f"DuckDNS 監視を開始します (sub={sub}, "
            f"node={cfg['node_host'] or 'なし'}, "
            f"cert={cfg['selfcert_domain'] or 'なし'})")
    # v1.72.6: 起動時にも世代整理を1回試す。前回削除に失敗した
    # 世代を、次の証明書更新まで持ち越さないため。
    try:
        _prune_cert_pairs(Path(data_dir) / "selfcert_pairs")
    except Exception:
        pass

    def save_state():
        try:
            state_path.write_text(json.dumps(state), encoding="utf-8")
        except Exception:
            pass

    tick = 0
    while True:
        time.sleep(60)
        tick += 1
        # DuckDNS の A レコード追随 (10分ごと、初回は2分後)
        if cfg["node_host"] and (tick == 2 or tick % 10 == 0):
            try:
                want = _resolve_a(cfg["node_host"])
                cur = _resolve_a(f"{sub}.duckdns.org")
                if want and cur and want != cur:
                    res = _duckdns_api(token, sub, ip=want)
                    _sc_log(f"DuckDNS を更新しました: {cur} -> {want} "
                            f"({res})")
                elif want and cur is None:
                    res = _duckdns_api(token, sub, ip=want)
                    _sc_log(f"DuckDNS を設定しました: {want} ({res})")
            except Exception as e:
                _sc_log(f"DuckDNS 確認でエラー: {e}")
        # 証明書の残り日数確認 (6時間ごと、初回は3分後)
        if cfg["selfcert_domain"] and cfg["tls_cert"] \
                and (tick == 3 or tick % 360 == 0):
            try:
                eff_cert, _eff_key = _selfcert_effective(
                    data_dir, cfg["tls_cert"], cfg["tls_key"])
                na = _cert_not_after(eff_cert)
                if na is None:
                    _sc_log("証明書の期限が読めませんでした")
                    continue
                days = (na - time.time()) / 86400.0
                if days > cfg["renew_days"]:
                    if tick == 3:
                        _sc_log(f"証明書の残りは {days:.0f} 日です")
                    continue
                now = time.time()
                if state.get("last_success") \
                        and now - state["last_success"] < 7 * 86400:
                    continue  # 更新直後の再実行防止
                if state.get("last_attempt") \
                        and now - state["last_attempt"] < 3 * 3600:
                    continue  # 失敗時の間引き
                state["last_attempt"] = now
                save_state()
                _sc_log(f"証明書の残りが {days:.1f} 日のため更新します")
                if _selfcert_renew(cfg, data_dir, state):
                    save_state()
                    if os.environ.get("SELFCERT_NO_EXEC", "") == "1" \
                            or not _ORIG_ARGV[0].endswith(".py"):
                        _sc_log("再実行は無効化されています "
                                "(次回起動時に新しい証明書が使われます)")
                    else:
                        _sc_log("新しい証明書で再実行します")
                        time.sleep(3)
                        os.execv(sys.executable,
                                 [sys.executable,
                                  os.path.abspath(_ORIG_ARGV[0])]
                                 + _ORIG_ARGV[1:])
            except Exception as e:
                _sc_log(f"証明書の確認/更新でエラー: {e}")


def main():
    _set_tz_jst()  # v1.33 (①): 時刻表示を JST に統一する
    _load_dotenv()  # v1.63: .env があれば取り込む (既存の環境優先)
    data_dir = Path(os.environ.get("DATA_DIR", "/data"))
    spool_dir = data_dir / "spool"
    state_path = str(data_dir / "seen.json")
    data_dir.mkdir(parents=True, exist_ok=True)

    album_urls = split_multi(os.environ.get("ALBUM_URL"))
    if not album_urls:
        # v1.26: 未設定でも終了しない。写真の取得・変換だけを止め、
        # フィードと調整WebUIは通常どおり起動する (アドオン版と同扱い)
        print("[epd-feed] WARNING: ALBUM_URL が未設定です。写真の取得・変換は"
              "行いませんが、フィードと調整WebUIは起動します。.env に設定すると"
              "次回起動から有効になります。", flush=True)
    if not split_multi(os.environ.get("ESP32_URL")):
        print("[epd-feed] WARNING: ESP32_URL が未設定です。Push送信は"
              "行いません (pull配信は利用できます)。", flush=True)
    token = os.environ.get("API_TOKEN", "")
    if len(token) < 16:
        # v1.35 (S2): トークン未設定ではフィード・調整WebUIの認証が
        # 全開放になってしまうため、起動を拒否する
        # v1.36.1 (G2): 最小長 16 文字未満のトークンも起動拒否する
        print("[epd-feed] ERROR: API_TOKEN が未設定か短すぎます"
              "(16文字以上必要です)。認証なしでは起動できないため"
              "終了します。.env に API_TOKEN を設定してください。",
              flush=True)
        sys.exit(1)
    # v1.36 (S4): TLS_CERT / TLS_KEY が両方設定されていれば、フィード
    # と調整WebUIの両方を HTTPS で待ち受ける。片方だけの設定は
    # HTTP への暗黙のフォールバックを避けるためエラーにする。
    # 未設定なら従来どおり HTTP (その旨をログに明示する)。
    tls_cert = os.environ.get("TLS_CERT", "").strip()
    tls_key = os.environ.get("TLS_KEY", "").strip()
    ssl_context = None
    if bool(tls_cert) != bool(tls_key):
        print("[epd-feed] ERROR: TLS_CERT と TLS_KEY は両方設定して"
              "ください。片方だけでは起動できません。", flush=True)
        sys.exit(1)
    if tls_cert:
        import ssl as _ssl
        try:
            eff_cert, eff_key = _selfcert_effective(
                data_dir, tls_cert, tls_key)
            ssl_context = _ssl.SSLContext(_ssl.PROTOCOL_TLS_SERVER)
            ssl_context.load_cert_chain(eff_cert, eff_key)
        except Exception as e:
            print(f"[epd-feed] ERROR: TLS 証明書を読み込めません: {e}",
                  flush=True)
            sys.exit(1)
        print("[epd-feed] TLS 有効: フィードと調整WebUIを HTTPS で"
              "待ち受けます", flush=True)
    else:
        print("[epd-feed] TLS 未設定: HTTP で待ち受けます (外部に"
              "公開する場合は TLS_CERT / TLS_KEY の設定を推奨します)",
              flush=True)
    rotate = env_int("PORTRAIT_ROTATE", -90)
    if rotate not in (90, -90):
        rotate = -90
    interval_min = env_int("INTERVAL_MINUTES", 60)

    FEED_STATE["expected"] = max(1, env_int("PULL_EXPECTED_DEVICES", 1))
    FEED_STATE["expected_gdeb"] = max(1, env_int("PULL_EXPECTED_DEVICES_GDEB", 1))
    panels_env = split_multi(os.environ.get("PANELS", ""))
    panels = [p for p in bridge.PANELS if p in panels_env] or list(bridge.PANELS)
    start_feed_server(spool_dir, env_int("FEED_PORT", 8766), token,
                      ssl_context)
    if adjust_ui is not None:
        try:
            adjust_ui.start_adjust_ui(
                env_int("ADJUST_PORT", 8767), album_urls,
                str(data_dir / "adjust.json"), token,
                {"panel": os.environ.get("PANEL", "gdep073e01"),
                 "orientation": os.environ.get("ORIENTATION", "landscape"),
                 "portrait_rotate": rotate,
                 # v1.15: 今すぐ配信が通常サイクルと同じ state キーと候補を
                 # 再現するために、サイクル設定も渡す
                 "fit": os.environ.get("FIT", "blur"),
                 "videos": os.environ.get("VIDEOS", "skip"),
                 "aspect": os.environ.get("ASPECT", "all"),
                 "panels": panels,
                 "burst_window_sec": env_int("BURST_WINDOW_SEC", 30),
                 # v1.16: 運用設定の基本値と /remote の差分比較用に env の
                 # 対応値も渡す (基本の配送方式は pull)
                 "interval_minutes": interval_min,
                 "limit_per_cycle": env_int("LIMIT_PER_CYCLE", 5),
                 "spool_limit": env_int("SPOOL_LIMIT", 0),
                 "mode": os.environ.get("MODE", "new"),
                 "newest_per_cycle": env_int("NEWEST_PER_CYCLE", 3),
                 "random_per_cycle": env_int("RANDOM_PER_CYCLE", 2),
                 "delivery_mode": "pull",
                 "pull_expected_devices": max(1, env_int("PULL_EXPECTED_DEVICES", 1)),
                 "pull_expected_devices_gdeb": max(1, env_int("PULL_EXPECTED_DEVICES_GDEB", 1)),
                 "feed_port": env_int("FEED_PORT", 8766),
                 "adjust_port": env_int("ADJUST_PORT", 8767),
                 # v1.19: 運用設定の基本値 (失敗通知) として渡す。
                 # 通知のしきい値は監視ループが env / 運用設定から決める
                 "alert_after_failures": env_int("ALERT_AFTER_FAILURES", 1),
                 "alert_notify_service": os.environ.get("ALERT_NOTIFY_SERVICE", "")},
                devices=split_multi(os.environ.get("ESP32_URL")),
                presets_path=str(data_dir / "presets.json"),
                env_file=str(Path(__file__).with_name(".env")),
                peer_url=os.environ.get("PEER_URL", ""),
                peer_token=os.environ.get("PEER_TOKEN", ""),
                # v1.40.12: 連携先が HA Ingress 経由のときの追加ヘッダ
                peer_auth_header=os.environ.get("PEER_AUTH_HEADER", ""),
                # v1.41: 報告+キュー方式 (PEER_INBOX=1 で郵便受け側、
                # PEER_REPORT=1 で報告側)
                peer_inbox=os.environ.get("PEER_INBOX", "") == "1",
                peer_report=os.environ.get("PEER_REPORT", "") == "1",
                # v1.42: 障害通知の Webhook。v1.45 で汎用化:
                # NOTIFY_WEBHOOK_URL を優先し、従来の
                # DISCORD_WEBHOOK_URL にフォールバックする
                discord_webhook=(os.environ.get("NOTIFY_WEBHOOK_URL", "")
                                 or os.environ.get("DISCORD_WEBHOOK_URL",
                                                   "")),
                # v1.25: メイン画面下部の相互リンク用 (未設定なら出さない)
                ha_url=os.environ.get("HA_URL", ""),
                # v1.36 (S4): TLS が有効なら調整WebUIも HTTPS で包む
                ssl_context=ssl_context)
        except Exception as e:
            print(f"[epd-feed] adjust-ui start FAILED: {e}", flush=True)
    threading.Thread(target=monitor_loop,
                     args=(interval_min, data_dir / "ops_settings.json"),
                     daemon=True).start()
    threading.Thread(target=hb_alert_loop, args=(data_dir,),
                     daemon=True).start()
    threading.Thread(target=cert_loop, args=(data_dir,),
                     daemon=True).start()
    # v1.64: セルフケア (DUCKDNS_TOKEN / DUCKDNS_SUBDOMAIN が
    # 設定されたときだけ中身が動く)
    threading.Thread(target=_selfcare_loop, args=(data_dir,),
                     daemon=True).start()
    # v1.56: GAS ミラー (環境変数 GAS_MIRROR / GAS_FEED_URL /
    # GAS_ADMIN_SECRET がそろったときだけ bridge 側が動く)
    threading.Thread(target=bridge.gas_mirror_loop,
                     args=(data_dir, spool_dir,
                           data_dir / "ops_settings.json"),
                     daemon=True).start()
    # v1.63: 公開ポートが1つしかない環境では、振り分け中継を
    # PUBLIC_PORT で追加起動する (未設定なら従来どおり2ポート)
    public_port = env_int("PUBLIC_PORT", 0)
    if public_port > 0:
        start_front_proxy(public_port, env_int("FEED_PORT", 8766),
                          env_int("ADJUST_PORT", 8767), ssl_context)

    argv = ["bridge.py", "--source", "shared"]
    for u in album_urls:
        argv += ["--url", u]
    for p in panels:
        argv += ["--panel", p]
    # v1.16: 運用設定で push/both へ切り替えられるよう、送信先と配送方式の
    # 基本値も渡す (基本は pull。ESP32_URL 未設定なら push は自動で無効化)
    for u in split_multi(os.environ.get("ESP32_URL")):
        argv += ["--esp32", u]
    argv += [
        "--out-dir", str(spool_dir),
        "--delivery-mode", "pull",
        "--ops-file", str(data_dir / "ops_settings.json"),
        "--token", token,
        "--fit", os.environ.get("FIT", "blur"),
        "--orientation", os.environ.get("ORIENTATION", "landscape"),
        "--portrait-rotate", str(rotate),
        "--videos", os.environ.get("VIDEOS", "skip"),
        "--burst-window-sec", str(env_int("BURST_WINDOW_SEC", 30)),
        "--limit", str(env_int("LIMIT_PER_CYCLE", 5)),
        "--mode", os.environ.get("MODE", "new"),
        "--aspect", os.environ.get("ASPECT", "all"),
        "--newest", str(env_int("NEWEST_PER_CYCLE", 3)),
        "--random-count", str(env_int("RANDOM_PER_CYCLE", 2)),
        "--adjust-file", str(data_dir / "adjust.json"),
        "--state", state_path,
        "--peer-url", os.environ.get("PEER_URL", ""),
        "--peer-token", os.environ.get("PEER_TOKEN", ""),
        "--peer-auth-header", os.environ.get("PEER_AUTH_HEADER", ""),
        "--interval", str(interval_min * 60),
    ]
    # v1.46: 主系/待機系の指定 (PEER_ROLE)。このサーバーが待機系に
    # 指定された場合だけ、連携先の見守り (調整WebUI 内の watchdog) が
    # 書く役割ファイルで配信をゲートする。指定が無ければ従来どおり
    # 常時 主系として配信する (ファイル自体も渡さない)。
    if bridge.peer_role_config() == "standby":
        role_file = data_dir / "peer_role.json"
        try:
            bridge.atomic_write_text(
                role_file, json.dumps(
                    {"role": "standby", "updated_at": time.time()},
                    ensure_ascii=False))
        except Exception:
            pass
        argv += ["--delivery-role-file", str(role_file)]
        print("[epd-feed] PEER_ROLE=standby: 待機系として起動します "
              "(連携先の障害で主系に昇格します)", flush=True)
    print(f"[epd-feed] start: albums={len(album_urls)} panels={','.join(panels)} "
          f"interval={interval_min}min expected_devices={FEED_STATE['expected']}"
          f"/gdeb={FEED_STATE['expected_gdeb']}", flush=True)
    if not album_urls:
        # v1.26: アルバム未設定では bridge の変換ループを起動せず、
        # フィード・調整WebUI・監視スレッドだけを動かし続ける
        print("[epd-feed] ALBUM_URL 未設定のため待機します "
              "(フィード・調整WebUIは動作中)", flush=True)
        while True:
            time.sleep(3600)
    sys.argv = argv
    bridge.main()


if __name__ == "__main__":
    main()
