import re
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Any, Optional, Set, Tuple

from app.core.config import chatbot_settings
from app.services import llm_client
from app.services.nlu.price_range import PriceRange, remove_price_phrases
from shared_common.logger import get_logger

import requests

logger = get_logger(__name__)

CONTEXT_BLOCK_RE = re.compile(r"## CONTEXT[^\n]*\n(.*?)(?:\n## |\Z)", re.DOTALL)
GREETING_MOCK_REPLY = (
    "Chào bạn! Tôi là trợ lý AI của ArecoX. Tôi có thể giúp bạn tìm sản phẩm, "
    "tra đơn hàng hoặc giải đáp chính sách. Bạn cần hỗ trợ gì hôm nay? 😊"
)

# Chuẩn hóa từ viết tắt / tiếng lóng / lỗi chính tả phổ biến của khách trước khi tách từ khóa.
ALIAS_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\bip\b", re.IGNORECASE), "iphone"),
    (re.compile(r"\bss\b", re.IGNORECASE), "samsung"),
    (re.compile(r"\b(dt|đt)\b", re.IGNORECASE), "điện thoại"),
    (re.compile(r"\b(lap\s*top|lap)\b", re.IGNORECASE), "laptop"),
    (re.compile(r"\btws\b", re.IGNORECASE), "tai nghe"),
    (re.compile(r"\bpdp\b", re.IGNORECASE), "pin dự phòng"),
    (re.compile(r"\btv\b", re.IGNORECASE), "tivi"),
    (re.compile(r"\bbl[uo]+t[o]+th\b", re.IGNORECASE), "bluetooth"),
]

SEARCH_STOPWORDS = {
    "tìm", "mua", "kiếm", "bán", "cho", "tôi", "xem", "có", "không", "giúp", "nhé", "ạ",
    "shop", "muốn", "cần", "sản", "phẩm", "hàng", "loại", "về", "tầm", "trung", "giá",
    "rẻ", "cao", "cấp", "khoảng", "một", "chút", "với", "là", "gì", "nào", "hả", "vậy",
    "để", "được", "dùm", "giùm", "ơi", "bạn", "arecox", "hộ", "em", "mình", "thông", "số",
    "cấu", "hình", "chi", "tiết", "máy", "này", "kia", "đó", "hỏi", "tư", "vấn", "báo",
    "k", "ko", "kô", "khum", "nha", "ad", "admin", "ad ơi", "cho tôi",
    "màu", "chống", "nước", "còn", "sao", "the", "co", "khong", "the nao", "vay",
    "thì", "nhất", "hơn", "vẫn", "cũng", "rồi", "đang", "sẽ", "đã", "mà", "thế",
    "kìa", "nhỉ", "nè", "ừ", "à", "chạy", "cái", "con", "nên", "chọn", "quà", "tặng", "bố", "mẹ",
    "người", "lớn", "tuổi", "dễ", "dùng", "to", "nhỏ", "lớn", "hay", "mang", "đi", "lại",
    "làm", "văn", "phòng", "đắt", "thấp", "nhiều", "bộ", "nhớ", "trong", "sp",
    "ram", "rom", "dung", "lượng",
}

COMPARISON_MARKERS = ["so sanh", "cai nao", "nao hon", "nao tot hon", "hay hon", "ngon hon", " vs "]
COMPARISON_CONNECTORS = [" vs ", " so voi ", " voi ", " va ", " hay ", " hoac "]

NAME_CATEGORY_TERMS = [
    "điện thoại", "pin dự phòng", "pin sạc", "ốp lưng", "bàn phím", "màn hình",
    "tai nghe", "máy ảnh", "đồng hồ", "loa", "sạc", "cáp", "chuột",
    "laptop", "macbook", "tivi", "ipad", "iphone", "airpods",
]
GIFT_TERMS = ["tai nghe", "loa", "sạc", "pin dự phòng", "ốp lưng", "đồng hồ", "chuột", "bàn phím"]
GIFT_MARKERS = ["qua", "goi y", "sinh nhat", "tang ban", "tang nguoi"]
PRICE_POOL_SIZE = 60
PRICE_RESULT_LIMIT = 5
CACHE_TTL_SECONDS = 300

# Ánh xạ từ khóa danh mục (trên text không dấu) -> slug danh mục gốc trong product-service
CATEGORY_SLUG_HINTS: List[Tuple[str, List[str]]] = [
    ("dien-thoai", ["dien thoai", "smartphone", "di dong", "iphone", "ipad", "tablet", "may tinh bang"]),
    ("laptop", ["laptop", "macbook", "may tinh xach tay", "mang di lai", "di chuyen", "gon nhe"]),
    ("tai-nghe", ["tai nghe", "loa", "mic", "am thanh", "airpods"]),
    ("dong-ho", ["dong ho", "smartwatch", "camera"]),
    ("phu-kien", ["phu kien", "pin du phong", "pin sac", "op lung", "ban phim", "chuot", "cap sac", "cu sac"]),
    ("man-hinh", ["man hinh", "pc", "may tinh de ban", "may in"]),
    ("tivi", ["tivi", "smart tv"]),
]


def _strip_diacritics(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return without_marks.replace("đ", "d").replace("Đ", "D")


SEARCH_STOPWORDS_STRIPPED = {_strip_diacritics(w) for w in SEARCH_STOPWORDS}


def expand_aliases(text: str) -> str:
    expanded = text
    for pattern, repl in ALIAS_PATTERNS:
        expanded = pattern.sub(repl, expanded)
    return expanded


def _split_comparison(query: str) -> Optional[tuple]:
    stripped = _strip_diacritics(query.lower())
    if not any(marker in stripped for marker in COMPARISON_MARKERS):
        return None
    for connector in COMPARISON_CONNECTORS:
        idx = stripped.find(connector)
        if idx != -1:
            left = query[:idx].strip()
            right = query[idx + len(connector):].strip()
            if left and right:
                return left, right
    return None


def _extract_search_keywords(text: str) -> str:
    expanded = expand_aliases(text)
    normalized = re.sub(r'\b(flip|fold|s|a|m)\s+(\d+)\b', r'\1\2', expanded, flags=re.IGNORECASE)
    cleaned = re.sub(r'[^\w\s]', ' ', normalized.lower())
    words = [
        w for w in cleaned.split()
        if w not in SEARCH_STOPWORDS and _strip_diacritics(w) not in SEARCH_STOPWORDS_STRIPPED and len(w) > 0
    ]
    return " ".join(words)


def _detect_price_sort(query: str) -> Optional[str]:
    """Nhận diện câu hỏi cực trị: 'rẻ nhất' / 'đắt nhất'."""
    plain = _strip_diacritics(query.lower())
    if any(k in plain for k in ("re nhat", "thap nhat", "it tien nhat", "gia mem nhat")):
        return "asc"
    if any(k in plain for k in ("dat nhat", "cao nhat", "mac nhat", "xin nhat")):
        return "desc"
    return None


def _mock_reply_from_context(system_prompt: str) -> Optional[str]:
    match = CONTEXT_BLOCK_RE.search(system_prompt)
    if not match:
        return None
    context = match.group(1).strip()
    if not context or context.startswith("Không tìm thấy"):
        return None

    first_entry = context.split("\n\n")[0]
    lines = first_entry.split("\n", 1)
    body = (lines[1] if len(lines) > 1 else lines[0]).strip()
    body = re.sub(r"\*\*(.+?)\*\*", r"\1", body)
    body = body.replace("**", "").replace("`", "")
    if len(body) > 400:
        body = body[:400].rsplit(" ", 1)[0] + "..."
    return f"Theo thông tin ArecoX tra được: {body}"


def _name_has(term: str, name: str) -> bool:
    name_words = set(re.findall(r"\w+", _strip_diacritics(name.lower())))
    return all(w in name_words for w in _strip_diacritics(term.lower()).split())


def _price_of(item: Dict[str, Any]) -> Optional[float]:
    for key in ("effectivePrice", "salePrice", "price"):
        value = item.get(key)
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
    return None


def _vnd(value: float) -> str:
    return f"{value:,.0f}đ".replace(",", ".")


class ProductRagService:
    """
    RAG over the live product catalog with alias expansion, category-aware filtering,
    price-extremum sorting, full-catalog fallback cache, and live inventory lookup.
    """

    def __init__(self) -> None:
        self._cache_lock = threading.Lock()
        self._catalog_cache: List[Dict[str, Any]] = []
        self._catalog_cached_at: float = 0.0
        self._category_ids_by_slug: Dict[str, Set[str]] = {}
        self._category_cached_at: float = 0.0

    def _get_category_map(self) -> Dict[str, Set[str]]:
        now = time.time()
        if self._category_ids_by_slug and (now - self._category_cached_at) < CACHE_TTL_SECONDS:
            return self._category_ids_by_slug

        with self._cache_lock:
            if self._category_ids_by_slug and (time.time() - self._category_cached_at) < CACHE_TTL_SECONDS:
                return self._category_ids_by_slug
            try:
                url = f"{chatbot_settings.PRODUCT_SERVICE_URL}/api/v1/public/categories/tree"
                resp = requests.get(url, timeout=3)
                resp.raise_for_status()
                tree = resp.json().get("data") or []
                mapping: Dict[str, Set[str]] = {}

                def _collect_ids(node: Dict[str, Any]) -> Set[str]:
                    ids = {str(node["id"])} if node.get("id") is not None else set()
                    for child in node.get("children") or []:
                        ids |= _collect_ids(child)
                    return ids

                for root in tree:
                    slug = (root.get("slug") or "").lower()
                    if slug:
                        mapping[slug] = _collect_ids(root)
                    for child in root.get("children") or []:
                        cslug = (child.get("slug") or "").lower()
                        if cslug:
                            mapping.setdefault(cslug, set()).update(_collect_ids(child))

                if mapping:
                    self._category_ids_by_slug = mapping
                    self._category_cached_at = time.time()
            except Exception as e:
                logger.warning(f"Failed to load category tree: {e}")
        return self._category_ids_by_slug

    def _get_catalog_pool(self) -> List[Dict[str, Any]]:
        now = time.time()
        if self._catalog_cache and (now - self._catalog_cached_at) < CACHE_TTL_SECONDS:
            return self._catalog_cache

        with self._cache_lock:
            if self._catalog_cache and (time.time() - self._catalog_cached_at) < CACHE_TTL_SECONDS:
                return self._catalog_cache
            try:
                url = f"{chatbot_settings.PRODUCT_SERVICE_URL}/api/v1/public/products/search"
                resp = requests.get(url, params={"q": "", "page": 0, "size": 1500}, timeout=5)
                resp.raise_for_status()
                items = resp.json().get("data", {}).get("content", [])
                if items:
                    self._catalog_cache = items
                    self._catalog_cached_at = time.time()
                    logger.info(f"Cached {len(items)} active products for chatbot RAG.")
            except Exception as e:
                logger.warning(f"Failed to refresh catalog cache: {e}")
        return self._catalog_cache

    def _detect_target_category_slug(self, query: str) -> Optional[str]:
        plain = _strip_diacritics(expand_aliases(query).lower())
        # Nếu câu đã nêu rõ "điện thoại" hoặc "laptop", ưu tiên tuyệt đối (tránh "màn to" khớp nhầm "man-hinh")
        if any(k in plain for k in ("dien thoai", "smartphone", "iphone", "di dong")):
            return "dien-thoai"
        if any(k in plain for k in ("laptop", "macbook", "mang di lai", "di chuyen", "gon nhe")):
            return "laptop"
        for slug, markers in CATEGORY_SLUG_HINTS:
            if any(m in plain for m in markers):
                return slug
        return None

    def _filter_by_category_slug(self, items: List[Dict[str, Any]], slug: Optional[str]) -> List[Dict[str, Any]]:
        if not slug:
            return items
        cat_map = self._get_category_map()
        allowed_ids = cat_map.get(slug)
        if not allowed_ids:
            return items
        filtered = [it for it in items if str(it.get("categoryId") or "") in allowed_ids]
        return filtered

    def _search_catalog_pool(self, query: str, slug: Optional[str] = None, limit: int = 5) -> List[Dict[str, Any]]:
        pool = self._get_catalog_pool()
        if not pool:
            return []
        if slug:
            pool = self._filter_by_category_slug(pool, slug)

        keywords = _extract_search_keywords(query)
        tokens = [t for t in _strip_diacritics(keywords).split() if t not in {"dien", "thoai"}]
        # Bỏ bớt từ khóa chỉ định danh mục chung nếu đã lọc theo slug
        if slug == "dien-thoai":
            tokens = [t for t in tokens if t not in {"dien", "thoai", "smartphone"}]
        elif slug == "laptop":
            tokens = [t for t in tokens if t not in {"laptop", "van", "phong"}]

        if not tokens:
            # Không có từ khóa lọc thêm -> ưu tiên sản phẩm bán chạy / rating cao
            ranked = sorted(
                pool,
                key=lambda c: (-(c.get("salesCount") or 0), -(c.get("ratingAvg") or 0), _price_of(c) or 0),
            )
            return ranked[:limit]

        scored: List[Tuple[int, Dict[str, Any]]] = []
        for item in pool:
            name_plain = _strip_diacritics((item.get("name") or "").lower())
            brand_plain = _strip_diacritics((item.get("brand") or "").lower())
            desc_plain = _strip_diacritics((item.get("description") or "").lower())
            score = 0
            matched_all_name_or_brand = True
            for tok in tokens:
                if tok in name_plain:
                    score += 5
                elif tok in brand_plain:
                    score += 4
                elif tok in desc_plain:
                    score += 1
                else:
                    matched_all_name_or_brand = False
            if score > 0:
                if matched_all_name_or_brand:
                    score += 10
                scored.append((score, item))

        scored.sort(key=lambda pair: (-pair[0], -(pair[1].get("salesCount") or 0), _price_of(pair[1]) or 0))
        return [item for _, item in scored[:limit]]

    def retrieve_context(self, query: str) -> List[Dict[str, Any]]:
        expanded_query = expand_aliases(query)
        halves = _split_comparison(expanded_query)
        if halves:
            left, right = halves
            merged: List[Dict[str, Any]] = []
            seen_ids = set()
            for side_query in (left, right):
                for item in self._search_one(side_query)[:3]:
                    if item.get("id") not in seen_ids:
                        seen_ids.add(item.get("id"))
                        merged.append(item)
            if merged:
                return self._attach_specs_and_stock(merged)

        target_slug = self._detect_target_category_slug(expanded_query)
        sort_dir = _detect_price_sort(expanded_query)

        # 1. Xử lý câu hỏi cực trị ("đắt nhất" / "rẻ nhất")
        if sort_dir is not None:
            pool = self._get_catalog_pool()
            if target_slug:
                pool = self._filter_by_category_slug(pool, target_slug)
            priced = [c for c in pool if _price_of(c) is not None]
            priced.sort(key=lambda c: _price_of(c), reverse=(sort_dir == "desc"))
            if priced:
                return self._attach_specs_and_stock(priced[:5])

        # 2. Tìm kiếm qua product-service, nhưng lọc chuẩn theo danh mục mục tiêu nếu có
        items = self._search_one(expanded_query, size=15)
        if target_slug:
            cat_filtered = self._filter_by_category_slug(items, target_slug)
            if cat_filtered:
                items = cat_filtered[:5]
            else:
                # Bị bẫy từ khóa phụ (VD: "điện thoại màn to" trả ra Màn hình) -> tìm lại trên catalog đúng danh mục
                items = self._search_catalog_pool(expanded_query, slug=target_slug, limit=5)
        else:
            items = items[:5]

        # 3. Fallback qua catalog cache nếu keyword search không ra (VD: thiếu dấu / ghép từ)
        if not items:
            items = self._search_catalog_pool(expanded_query, slug=target_slug, limit=5)

        return self._attach_specs_and_stock(items)

    def _attach_specs_and_stock(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not items:
            return items

        url_template = f"{chatbot_settings.PRODUCT_SERVICE_URL}/api/v1/public/products/{{}}"

        def _fetch_spec(item: Dict[str, Any]) -> None:
            product_id = item.get("id")
            if product_id is None:
                item["_specs"] = {}
                return
            try:
                resp = requests.get(url_template.format(product_id), timeout=3)
                resp.raise_for_status()
                attributes = (resp.json().get("data") or {}).get("attributes")
                item["_specs"] = attributes if isinstance(attributes, dict) else {}
            except Exception as e:
                logger.warning(f"Failed to fetch specs for product {product_id}: {e}")
                item["_specs"] = {}

        def _fetch_batch_stock() -> Dict[int, int]:
            ids = [str(it["id"]) for it in items if it.get("id") is not None]
            if not ids:
                return {}
            try:
                inv_url = f"{chatbot_settings.INVENTORY_SERVICE_URL}/api/v1/inventories/batch"
                resp = requests.get(inv_url, params={"productIds": ",".join(ids)}, timeout=2)
                resp.raise_for_status()
                rows = resp.json().get("data") or []
                totals: Dict[int, int] = {}
                for row in rows:
                    pid = row.get("productId")
                    qty = row.get("quantity") or 0
                    if pid is not None:
                        totals[int(pid)] = totals.get(int(pid), 0) + int(qty)
                return totals
            except Exception as e:
                logger.warning(f"Failed to fetch batch stock: {e}")
                return {}

        with ThreadPoolExecutor(max_workers=len(items) + 1) as pool:
            stock_future = pool.submit(_fetch_batch_stock)
            list(pool.map(_fetch_spec, items))
            stock_map = stock_future.result()

        for item in items:
            pid = item.get("id")
            if pid is not None and int(pid) in stock_map:
                item["_stock"] = stock_map[int(pid)]

        return items

    def retrieve_in_price_range(self, query: str, price_range: PriceRange) -> tuple:
        expanded = expand_aliases(query)
        rest = remove_price_phrases(expanded)
        rest_plain = _strip_diacritics(rest.lower())

        target_slug = self._detect_target_category_slug(rest)
        terms = [t for t in NAME_CATEGORY_TERMS if _strip_diacritics(t) in rest_plain]
        terms = [t for t in terms if not any(t != o and _strip_diacritics(t) in _strip_diacritics(o) for o in terms)]
        keywords = _extract_search_keywords(rest)
        gift = not terms and not target_slug and (not keywords or any(m in rest_plain for m in GIFT_MARKERS))

        # Lấy pool đầy đủ từ catalog cache để đảm bảo không sót sản phẩm (VD: HONOR/OPPO không chứa chữ "Điện thoại" trong tên)
        catalog_pool = self._get_catalog_pool()
        candidates: Dict[Any, Dict[str, Any]] = {}

        if catalog_pool:
            pool_filtered = self._filter_by_category_slug(catalog_pool, target_slug) if target_slug else catalog_pool
            extra_tokens = [] if gift else [
                t for t in _strip_diacritics(keywords).split()
                if t not in {"dien", "thoai", "smartphone", "laptop"}
            ]
            for item in pool_filtered:
                if extra_tokens:
                    haystack = _strip_diacritics(f"{item.get('name', '')} {item.get('brand', '')}".lower())
                    if not all(tok in haystack for tok in extra_tokens):
                        continue
                candidates[item.get("id")] = item
        elif terms or gift:
            for term in terms or GIFT_TERMS:
                for item in self._search_one(term, size=PRICE_POOL_SIZE):
                    if _name_has(term, item.get("name") or ""):
                        candidates.setdefault(item.get("id"), item)
        else:
            for item in self._search_one(rest, size=PRICE_POOL_SIZE):
                candidates.setdefault(item.get("id"), item)

        pool = [c for c in candidates.values() if _price_of(c) is not None]
        in_range = [c for c in pool if price_range.contains(_price_of(c))]
        label = ", ".join(terms) if terms else ("quà tặng/phụ kiện" if gift else (keywords or "sản phẩm"))

        if in_range:
            in_range.sort(key=lambda c: (-(c.get("ratingAvg") or 0), -(c.get("salesCount") or 0), _price_of(c)))
            picked = self._diverse(in_range, PRICE_RESULT_LIMIT, by_term=terms or (GIFT_TERMS if gift else []))
            note = f"Các sản phẩm ({label}) có giá {price_range.describe()} đang bán tại ArecoX:"
            return self._attach_specs_and_stock(picked), note

        def distance(c):
            price = _price_of(c)
            if price_range.max_price is not None and price > price_range.max_price:
                return price - price_range.max_price
            if price_range.min_price is not None and price < price_range.min_price:
                return price_range.min_price - price
            return 0.0

        nearest = sorted(pool, key=distance)[:3]
        if not nearest:
            return [], f"KHÔNG có sản phẩm ({label}) nào có giá {price_range.describe()} trong kho."
        note = (
            f"KHÔNG có sản phẩm ({label}) nào có giá {price_range.describe()} trong kho. "
            f"Phải nói rõ điều này với khách. Các sản phẩm GẦN khoảng giá nhất (NGOÀI khoảng giá, chỉ để tham khảo):"
        )
        return self._attach_specs_and_stock(nearest), note

    @staticmethod
    def _diverse(items: List[Dict[str, Any]], limit: int, by_term: List[str]) -> List[Dict[str, Any]]:
        if len(by_term) <= 1:
            return items[:limit]
        buckets: Dict[str, List[Dict[str, Any]]] = {}
        for item in items:
            key = next((t for t in by_term if _name_has(t, item.get("name") or "")), "")
            buckets.setdefault(key, []).append(item)
        out: List[Dict[str, Any]] = []
        while len(out) < limit and any(buckets.values()):
            for key in list(buckets):
                if buckets[key] and len(out) < limit:
                    out.append(buckets[key].pop(0))
        return out

    def _search_one(self, query: str, size: int = 5) -> List[Dict[str, Any]]:
        keywords = _extract_search_keywords(query)
        logger.info(f"Retrieving product context for query: '{query}' -> keywords: '{keywords}'")
        url = f"{chatbot_settings.PRODUCT_SERVICE_URL}/api/v1/public/products/search"

        def _do_search(q: str, size: int = 5) -> List[Dict[str, Any]]:
            if not q or not q.strip():
                return []
            try:
                resp = requests.get(url, params={"q": q.strip(), "page": 0, "size": size}, timeout=3)
                resp.raise_for_status()
                return resp.json().get("data", {}).get("content", [])
            except Exception as e:
                logger.warning(f"Product search failed for '{q}': {e}")
                return []

        items = _do_search(keywords, size)
        if items:
            return items

        no_specs = re.sub(r'\b(\d+gb|\d+tb|5g|4g|lte)\b', '', keywords, flags=re.IGNORECASE).strip()
        no_specs = re.sub(r'\s+', ' ', no_specs)
        if no_specs and no_specs != keywords:
            items = _do_search(no_specs, size)
            if items:
                return items

        words = keywords.split()
        model_tokens = [w for w in words if any(c.isdigit() for c in w) or w in {"flip", "fold", "ultra", "plus", "pro", "max", "air"}]
        if model_tokens:
            model_query = " ".join(model_tokens)
            items = _do_search(model_query, size)
            if items:
                return items

        for w in reversed(words):
            if w in {"samsung", "apple", "xiaomi", "asus", "dell", "hp", "lenovo", "oppo"}:
                continue
            if len(w) < 3:
                continue
            items = _do_search(w, size)
            if items:
                return items

        if words and len(words[0]) >= 3:
            return _do_search(words[0], size)

        return []

    def format_context_string(self, items: List[Dict[str, Any]], note: Optional[str] = None) -> str:
        if not items:
            return note or "Không tìm thấy sản phẩm nào trong kho khớp trực tiếp với mô tả."

        context_lines = []
        for idx, item in enumerate(items):
            price = item.get("effectivePrice") or item.get("price")
            desc = item.get("description") or ""
            clean_desc = re.sub(r'<[^>]+>', ' ', desc).strip()
            clean_desc = re.sub(r'\s+', ' ', clean_desc)
            if len(clean_desc) > 350:
                clean_desc = clean_desc[:350] + "..."

            line = (
                f"{idx+1}. Tên: {item.get('name')}, Hãng: {item.get('brand')}, Giá: {price:,.0f}đ"
                if isinstance(price, (int, float))
                else f"{idx+1}. Tên: {item.get('name')}, Hãng: {item.get('brand')}, Giá: {price}đ"
            )

            stock = item.get("_stock")
            if isinstance(stock, int):
                line += f", Tồn kho: {'Còn hàng (' + str(stock) + ' sản phẩm)' if stock > 0 else 'Tạm hết hàng (0)'}"

            specs = item.get("_specs") or {}
            if specs:
                spec_str = ", ".join(f"{k}: {v}" for k, v in specs.items() if v)
                if spec_str:
                    line += f"\n   Thông số kỹ thuật: {spec_str}"

            if clean_desc:
                line += f"\n   Mô tả: {clean_desc}"
            context_lines.append(line)
        if note:
            context_lines.insert(0, note)
        return "\n".join(context_lines)

    def generate_reply(
        self, system_prompt: str, chat_history: List[Dict[str, Any]], current_message: str
    ) -> str:
        try:
            text = llm_client.generate_text(system_prompt, chat_history, current_message)
            if text:
                return text
        except Exception as e:
            logger.error(f"LLM call failed, falling back to mock: {e}")

        logger.info("Using mock response generator...")
        return _mock_reply_from_context(system_prompt) or GREETING_MOCK_REPLY


product_rag_service = ProductRagService()
