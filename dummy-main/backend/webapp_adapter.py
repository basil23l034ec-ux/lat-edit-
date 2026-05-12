from flask import Blueprint, jsonify, request
from backend.wallet import get_balance, add_money, pay
from backend.voice import set_language, speak_once

webapp_bp = Blueprint('webapp_bp', __name__, url_prefix='/webapp')

# Tracking logic intentionally removed.
state = {
    "connected": False,
    "tracking": False,
    "camera": False,
    "lidar": False,
}


@webapp_bp.route('/connect', methods=['POST'])
def connect():
    data = request.json or {}
    lang = data.get("lang", "en")
    set_language(lang)
    state["connected"] = True
    state["tracking"] = False
    state["camera"] = True
    state["lidar"] = False
    speak_once("pairing_started", cooldown=2.0, lang=lang)
    speak_once("ready_to_follow", cooldown=2.0, lang=lang)
    return jsonify({
        "status": "success",
        "message": "Connected. Pi camera is on and the system is ready to follow.",
        "state": state,
    })


@webapp_bp.route('/status', methods=['GET'])
def webapp_status():
    return jsonify({
        "status": "success",
        "state": state,
    })


@webapp_bp.route('/camera', methods=['POST'])
def camera_control():
    data = request.json or {}
    action = data.get("action", "on")
    lang = data.get("lang", "en")
    set_language(lang)

    state["connected"] = action != "off"
    state["tracking"] = False
    state["camera"] = action != "off"
    state["lidar"] = False
    if state["camera"]:
        speak_once("camera_on", cooldown=2.0, lang=lang)
    else:
        speak_once("camera_off", cooldown=2.0, lang=lang)

    return jsonify({
        "status": "success",
        "message": "Camera enabled" if state["camera"] else "Camera disabled",
        "state": state,
    })


@webapp_bp.route('/sensors', methods=['POST'])
def toggle_sensors():
    _ = request.json or {}
    return jsonify({
        "status": "disabled",
        "message": "Camera/LiDAR toggle is disabled because tracking logic was removed.",
        "state": state,
    }), 410


@webapp_bp.route('/tracking', methods=['POST'])
def tracking():
    _ = request.json or {}
    state["tracking"] = False
    return jsonify({
        "status": "disabled",
        "message": "Tracking endpoint is disabled because tracking logic was removed.",
        "state": state,
    }), 410


@webapp_bp.route('/emergency', methods=['POST'])
def emergency():
    state["tracking"] = False
    state["camera"] = False
    state["lidar"] = False
    state["connected"] = False
    speak_once("system_stopped", cooldown=2.0)
    return jsonify({"status": "emergency_stop_engaged", "state": state})


@webapp_bp.route('/products', methods=['GET'])
def proxy_products():
    try:
        from backend.db import get_all_products
        return jsonify(get_all_products())
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@webapp_bp.route('/cart', methods=['GET'])
def get_cart():
    try:
        from backend.db import get_cart_items
        cart = get_cart_items()
        total = sum(item['final_price'] * item['qty'] for item in cart.values())
        return jsonify({"items": cart, "total": total, "currency": "INR"})
    except Exception:
        return jsonify({"items": {}, "total": 0, "currency": "INR"})


@webapp_bp.route('/rfid', methods=['POST'])
def proxy_rfid():
    try:
        from backend.db import get_ui_settings, get_product, add_to_cart, get_cart_items
        from backend.app import update_trolley_heartbeat
        import json

        data = request.json or {}
        uid = data.get("uid")

        settings = get_ui_settings()
        frozen_list = json.loads(settings.get('frozen_products', '[]'))

        if uid in frozen_list:
            return jsonify({"status": "error", "message": "Item blocked by Admin"}), 403

        product = get_product(uid)
        if not product:
            return jsonify({"status": "error", "message": "Product not found", "uid": uid}), 404

        add_to_cart(uid)
        cart = get_cart_items()
        update_trolley_heartbeat(cart)

        return jsonify({"status": "ok", "cart": cart})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@webapp_bp.route('/cart/remove', methods=['POST'])
def proxy_remove_from_cart():
    try:
        from backend.db import remove_from_cart, get_cart_items
        from backend.app import update_trolley_heartbeat

        data = request.json or {}
        uid = data.get("uid")

        if remove_from_cart(uid):
            cart = get_cart_items()
            update_trolley_heartbeat(cart)
            return jsonify({"status": "ok", "cart": cart})

        return jsonify({"status": "error", "message": "Item not in cart or could not be removed"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@webapp_bp.route('/checkout', methods=['POST'])
def proxy_checkout():
    try:
        from backend.db import get_cart_items, record_sale
        from backend.app import TROLLEY_SESSIONS

        data = request.json or {}
        discount_percent = float(data.get('discount', 0))

        cart = get_cart_items()
        if not cart:
            return jsonify({"status": "error", "message": "Cart is empty"}), 400

        total = sum(item['final_price'] * item['qty'] for item in cart.values())
        order = record_sale(cart, total, discount_percent)

        if 'T001' in TROLLEY_SESSIONS:
            del TROLLEY_SESSIONS['T001']

        speak_once("shopping_thanks", cooldown=2.0)

        return jsonify({"status": "ok", "message": "Checkout successful", "order": order})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@webapp_bp.route('/promotions', methods=['GET'])
def proxy_promotions():
    try:
        from backend.db import get_all_products
        from datetime import datetime

        products = get_all_products()
        active_promos = []
        current_time = datetime.now()

        for p in products.values():
            if p.get('discount', 0) > 0:
                is_expired = False
                if p.get('promotion_expiry'):
                    try:
                        expiry = datetime.strptime(p['promotion_expiry'], "%Y-%m-%d")
                        if current_time > expiry:
                            is_expired = True
                    except Exception:
                        pass
                if not is_expired:
                    active_promos.append(p)

        return jsonify(active_promos)
    except Exception:
        return jsonify([])


@webapp_bp.route('/wallet', methods=['GET'])
def get_wallet():
    try:
        return jsonify({"balance": get_balance(), "currency": "INR"})
    except Exception:
        return jsonify({"balance": 0, "currency": "INR"})


@webapp_bp.route('/wallet/add', methods=['POST'])
def add_wallet_money():
    try:
        data = request.json or {}
        amount = data.get("amount", 0)
        new_balance = add_money(amount)
        return jsonify({"status": "success", "balance": new_balance, "currency": "INR"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@webapp_bp.route('/wallet/pay', methods=['POST'])
def pay_wallet():
    try:
        data = request.json or {}
        amount = data.get("amount", 0)
        success, new_balance = pay(amount)
        if success:
            return jsonify({"status": "success", "balance": new_balance, "currency": "INR"})
        return jsonify({"status": "error", "message": "Insufficient funds"}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@webapp_bp.route('/analytics', methods=['GET'])
def get_analytics():
    try:
        from backend.db import get_sales_history
        import json
        from datetime import datetime

        sales = get_sales_history()
        now = datetime.now()
        weekly = [0.0] * 7
        monthly = [0.0] * 4
        categories = {}

        for s in sales:
            try:
                dt = datetime.strptime(s.get('timestamp', ''), "%Y-%m-%dT%H:%M:%S.%f")
            except Exception:
                try:
                    dt = datetime.fromisoformat(s.get('timestamp', ''))
                except Exception:
                    dt = now

            days_ago = (now - dt).days
            total = s.get('total', 0.0)

            if 0 <= days_ago < 7:
                weekly[6 - days_ago] += total

            weeks_ago = days_ago // 7
            if 0 <= weeks_ago < 4:
                monthly[3 - weeks_ago] += total

            items = s.get('items', [])
            if isinstance(items, str):
                try:
                    items = json.loads(items)
                except Exception:
                    items = []

            for item in items:
                cat = item.get('category', 'OTHER')
                price = item.get('final_price', item.get('price', 0))
                qty = item.get('qty', 1)
                categories[cat] = categories.get(cat, 0.0) + (price * qty)

        return jsonify({"weekly": weekly, "monthly": monthly, "categories": categories})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@webapp_bp.route('/receipts', methods=['GET'])
def get_all_receipts():
    try:
        from backend.db import get_sales_history
        return jsonify(get_sales_history())
    except Exception:
        return jsonify([])
