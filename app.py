import csv
import io
import os
from datetime import date
from functools import wraps

from flask import Flask, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from flask_wtf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, User, Provider, Client, Bill, Issue
from forms import (
    LoginForm, ProviderForm, ClientForm, BillForm, IssueForm, ChangePasswordForm
)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "ispman.db")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "change-this-secret-key-in-production"),
    SQLALCHEMY_DATABASE_URI=f"sqlite:///{DB_PATH}",
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
)

db.init_app(app)
csrf = CSRFProtect(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "يرجى تسجيل الدخول أولاً."
login_manager.login_message_category = "warning"




@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def provider_scope(provider_id):
    if current_user.role == "admin":
        return
    if current_user.provider_id != provider_id:
        abort(403)


def get_client_or_404(client_id):
    client = db.session.get(Client, client_id)
    if not client:
        abort(404)
    provider_scope(client.provider_id)
    return client


def get_bill_or_404(bill_id):
    bill = db.session.get(Bill, bill_id)
    if not bill:
        abort(404)
    provider_scope(bill.provider_id)
    return bill


def get_issue_or_404(issue_id):
    issue = db.session.get(Issue, issue_id)
    if not issue:
        abort(404)
    provider_scope(issue.provider_id)
    return issue


@app.before_request
def enable_sqlite_foreign_keys():
    try:
        db.session.execute(db.text("PRAGMA foreign_keys=ON"))
    except Exception:
        pass


@app.context_processor
def inject_globals():
    return {
        "today": date.today(),
        "app_name": "ISP Man",
    }


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data.strip()).first()
        if user and user.is_active and check_password_hash(user.password_hash, form.password.data):
            login_user(user)
            flash("تم تسجيل الدخول بنجاح.", "success")
            return redirect(url_for("dashboard"))
        flash("اسم المستخدم أو كلمة المرور غير صحيحة.", "danger")
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("تم تسجيل الخروج.", "info")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "admin":
        stats = {
            "providers": Provider.query.count(),
            "clients": Client.query.count(),
            "bills": Bill.query.count(),
            "issues": Issue.query.count(),
        }
        return render_template("dashboard.html", stats=stats)

    provider_id = current_user.provider_id
    clients_count = Client.query.filter_by(provider_id=provider_id).count()
    unpaid = Bill.query.filter_by(provider_id=provider_id, payment_status="unpaid").all()
    open_issues = Issue.query.filter_by(provider_id=provider_id).filter(
        Issue.status.in_(["open", "in_progress"])
    ).count()
    stats = {
        "clients": clients_count,
        "unpaid_bills": len(unpaid),
        "open_issues": open_issues,
        "outstanding": sum((b.amount for b in unpaid), 0),
    }
    return render_template("dashboard.html", stats=stats)


# -------------------- Admin / Providers --------------------

@app.route("/providers")
@role_required("admin")
def providers():
    rows = Provider.query.order_by(Provider.name.asc()).all()
    return render_template("providers.html", providers=rows)


@app.route("/providers/add", methods=["GET", "POST"])
@role_required("admin")
def provider_add():
    form = ProviderForm()
    if form.validate_on_submit():
        if not form.password.data:
            form.password.errors.append("كلمة المرور مطلوبة عند إضافة مزود.")
            return render_template("provider_form.html", form=form, title="إضافة مزود")
        provider = Provider(
            name=form.name.data.strip(),
            email=form.email.data.strip() if form.email.data else None,
            phone=form.phone.data.strip() if form.phone.data else None,
            address=form.address.data.strip() if form.address.data else None,
            subscription_expiry=form.subscription_expiry.data,
        )
        username = form.username.data.strip()
        if User.query.filter_by(username=username).first():
            flash("اسم المستخدم مستخدم بالفعل.", "danger")
            return render_template("provider_form.html", form=form, title="إضافة مزود")
        provider.user = User(
            username=username,
            password_hash=generate_password_hash(form.password.data),
            role="provider_manager",
            is_active=True,
        )
        db.session.add(provider)
        db.session.commit()
        flash("تمت إضافة المزود وحساب مديره.", "success")
        return redirect(url_for("providers"))
    return render_template("provider_form.html", form=form, title="إضافة مزود")


@app.route("/providers/<int:provider_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def provider_edit(provider_id):
    provider = db.session.get(Provider, provider_id)
    if not provider:
        abort(404)
    form = ProviderForm(obj=provider)
    form.username.data = provider.user.username if provider.user else ""
    if request.method == "GET":
        form.password.data = ""

    if form.validate_on_submit():
        existing = User.query.filter_by(username=form.username.data.strip()).first()
        if existing and provider.user and existing.id != provider.user.id:
            flash("اسم المستخدم مستخدم بالفعل.", "danger")
            return render_template("provider_form.html", form=form, title="تعديل المزود")
        if existing and not provider.user:
            flash("اسم المستخدم مستخدم بالفعل.", "danger")
            return render_template("provider_form.html", form=form, title="تعديل المزود")

        provider.name = form.name.data.strip()
        provider.email = form.email.data.strip() if form.email.data else None
        provider.phone = form.phone.data.strip() if form.phone.data else None
        provider.address = form.address.data.strip() if form.address.data else None
        provider.subscription_expiry = form.subscription_expiry.data

        if not provider.user:
            provider.user = User(
                username=form.username.data.strip(),
                password_hash=generate_password_hash(form.password.data),
                role="provider_manager",
                is_active=True,
            )
        else:
            provider.user.username = form.username.data.strip()
            if form.password.data:
                provider.user.password_hash = generate_password_hash(form.password.data)

        db.session.commit()
        flash("تم تحديث بيانات المزود.", "success")
        return redirect(url_for("providers"))

    return render_template("provider_form.html", form=form, title="تعديل المزود")


@app.post("/providers/<int:provider_id>/delete")
@role_required("admin")
def provider_delete(provider_id):
    provider = db.session.get(Provider, provider_id)
    if not provider:
        abort(404)
    provider_user = provider.user
    db.session.delete(provider)
    if provider_user:
        db.session.delete(provider_user)
    db.session.commit()
    flash("تم حذف المزود وحسابه وجميع بياناته المرتبطة.", "success")
    return redirect(url_for("providers"))


@app.route("/admin/password", methods=["GET", "POST"])
@role_required("admin")
def admin_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not check_password_hash(current_user.password_hash, form.current_password.data):
            flash("كلمة المرور الحالية غير صحيحة.", "danger")
        else:
            current_user.password_hash = generate_password_hash(form.new_password.data)
            db.session.commit()
            flash("تم تغيير كلمة مرور المدير.", "success")
            return redirect(url_for("dashboard"))
    return render_template("change_password.html", form=form)


# -------------------- Clients --------------------

@app.route("/clients")
@login_required
def clients():
    query = Client.query
    if current_user.role != "admin":
        query = query.filter_by(provider_id=current_user.provider_id)
    rows = query.order_by(Client.name.asc()).all()
    return render_template("clients.html", clients=rows)


@app.route("/clients/add", methods=["GET", "POST"])
@role_required("admin", "provider_manager")
def client_add():
    form = ClientForm()
    if current_user.role != "admin":
        form.provider_id.data = current_user.provider_id
        form.provider_id.render_kw = {"disabled": True}
        provider_id = current_user.provider_id
    else:
        provider_id = form.provider_id.data

    providers_list = Provider.query.order_by(Provider.name.asc()).all()
    if form.validate_on_submit():
        provider_id = current_user.provider_id if current_user.role != "admin" else form.provider_id.data
        client = Client(
            provider_id=provider_id,
            name=form.name.data.strip(),
            email=form.email.data.strip() if form.email.data else None,
            phone=form.phone.data.strip() if form.phone.data else None,
            address=form.address.data.strip() if form.address.data else None,
            service_type=form.service_type.data.strip() if form.service_type.data else None,
            speed_mbps=form.speed_mbps.data,
            monthly_price=form.monthly_price.data,
        )
        db.session.add(client)
        db.session.commit()
        flash("تمت إضافة العميل.", "success")
        return redirect(url_for("clients"))
    return render_template("client_form.html", form=form, providers=providers_list, title="إضافة عميل")


@app.route("/clients/<int:client_id>/edit", methods=["GET", "POST"])
@role_required("admin", "provider_manager")
def client_edit(client_id):
    client = get_client_or_404(client_id)
    form = ClientForm(obj=client)
    providers_list = Provider.query.order_by(Provider.name.asc()).all()
    if current_user.role != "admin":
        form.provider_id.data = client.provider_id
    if form.validate_on_submit():
        client.provider_id = client.provider_id if current_user.role != "admin" else form.provider_id.data
        client.name = form.name.data.strip()
        client.email = form.email.data.strip() if form.email.data else None
        client.phone = form.phone.data.strip() if form.phone.data else None
        client.address = form.address.data.strip() if form.address.data else None
        client.service_type = form.service_type.data.strip() if form.service_type.data else None
        client.speed_mbps = form.speed_mbps.data
        client.monthly_price = form.monthly_price.data
        db.session.commit()
        flash("تم تحديث العميل.", "success")
        return redirect(url_for("clients"))
    return render_template("client_form.html", form=form, providers=providers_list, title="تعديل عميل")


@app.post("/clients/<int:client_id>/delete")
@role_required("admin", "provider_manager")
def client_delete(client_id):
    client = get_client_or_404(client_id)
    db.session.delete(client)
    db.session.commit()
    flash("تم حذف العميل وبيانات الفواتير والمشكلات التابعة له.", "success")
    return redirect(url_for("clients"))


# -------------------- Bills --------------------

@app.route("/bills")
@login_required
def bills():
    query = Bill.query
    if current_user.role != "admin":
        query = query.filter_by(provider_id=current_user.provider_id)
    rows = query.order_by(Bill.year.desc(), Bill.month.desc(), Bill.id.desc()).all()
    return render_template("bills.html", bills=rows)


@app.route("/bills/add", methods=["GET", "POST"])
@role_required("admin", "provider_manager")
def bill_add():
    form = BillForm()
    providers_list = Provider.query.order_by(Provider.name.asc()).all()
    if current_user.role != "admin":
        form.provider_id.data = current_user.provider_id

    if form.validate_on_submit():
        provider_id = current_user.provider_id if current_user.role != "admin" else form.provider_id.data
        client = db.session.get(Client, form.client_id.data)
        if not client or client.provider_id != provider_id:
            form.client_id.errors.append("العميل غير صالح لهذا المزود.")
            return render_template("bill_form.html", form=form, providers=providers_list, clients=[], title="إضافة فاتورة")
        bill = Bill(
            provider_id=provider_id,
            client_id=form.client_id.data,
            amount=form.amount.data,
            month=form.month.data,
            year=form.year.data,
            payment_status=form.payment_status.data,
        )
        db.session.add(bill)
        db.session.commit()
        flash("تمت إضافة الفاتورة.", "success")
        return redirect(url_for("bills"))

    selected_provider = form.provider_id.data if current_user.role == "admin" else current_user.provider_id
    clients_list = Client.query.filter_by(provider_id=selected_provider).order_by(Client.name.asc()).all() if selected_provider else []
    return render_template("bill_form.html", form=form, providers=providers_list, clients=clients_list, title="إضافة فاتورة")


@app.route("/bills/<int:bill_id>/edit", methods=["GET", "POST"])
@role_required("admin", "provider_manager")
def bill_edit(bill_id):
    bill = get_bill_or_404(bill_id)
    form = BillForm(obj=bill)
    providers_list = Provider.query.order_by(Provider.name.asc()).all()
    if current_user.role != "admin":
        form.provider_id.data = bill.provider_id

    if form.validate_on_submit():
        provider_id = current_user.provider_id if current_user.role != "admin" else form.provider_id.data
        client = db.session.get(Client, form.client_id.data)
        if not client or client.provider_id != provider_id:
            form.client_id.errors.append("العميل غير صالح لهذا المزود.")
        else:
            bill.provider_id = provider_id
            bill.client_id = form.client_id.data
            bill.amount = form.amount.data
            bill.month = form.month.data
            bill.year = form.year.data
            bill.payment_status = form.payment_status.data
            db.session.commit()
            flash("تم تحديث الفاتورة.", "success")
            return redirect(url_for("bills"))

    selected_provider = form.provider_id.data if current_user.role == "admin" else current_user.provider_id
    clients_list = Client.query.filter_by(provider_id=selected_provider).order_by(Client.name.asc()).all() if selected_provider else []
    return render_template("bill_form.html", form=form, providers=providers_list, clients=clients_list, title="تعديل فاتورة")


@app.post("/bills/<int:bill_id>/delete")
@role_required("admin", "provider_manager")
def bill_delete(bill_id):
    bill = get_bill_or_404(bill_id)
    db.session.delete(bill)
    db.session.commit()
    flash("تم حذف الفاتورة.", "success")
    return redirect(url_for("bills"))


# -------------------- Issues --------------------

@app.route("/issues")
@login_required
def issues():
    query = Issue.query
    if current_user.role != "admin":
        query = query.filter_by(provider_id=current_user.provider_id)
    rows = query.order_by(Issue.id.desc()).all()
    return render_template("issues.html", issues=rows)


@app.route("/issues/add", methods=["GET", "POST"])
@role_required("admin", "provider_manager")
def issue_add():
    form = IssueForm()
    providers_list = Provider.query.order_by(Provider.name.asc()).all()
    if current_user.role != "admin":
        form.provider_id.data = current_user.provider_id

    if form.validate_on_submit():
        provider_id = current_user.provider_id if current_user.role != "admin" else form.provider_id.data
        client = db.session.get(Client, form.client_id.data)
        if not client or client.provider_id != provider_id:
            form.client_id.errors.append("العميل غير صالح لهذا المزود.")
            return render_template("issue_form.html", form=form, providers=providers_list, clients=[], title="إضافة مشكلة")
        issue = Issue(
            provider_id=provider_id,
            client_id=form.client_id.data,
            description=form.description.data.strip(),
            status=form.status.data,
        )
        db.session.add(issue)
        db.session.commit()
        flash("تمت إضافة المشكلة.", "success")
        return redirect(url_for("issues"))

    selected_provider = form.provider_id.data if current_user.role == "admin" else current_user.provider_id
    clients_list = Client.query.filter_by(provider_id=selected_provider).order_by(Client.name.asc()).all() if selected_provider else []
    return render_template("issue_form.html", form=form, providers=providers_list, clients=clients_list, title="إضافة مشكلة")


@app.route("/issues/<int:issue_id>/edit", methods=["GET", "POST"])
@role_required("admin", "provider_manager")
def issue_edit(issue_id):
    issue = get_issue_or_404(issue_id)
    form = IssueForm(obj=issue)
    providers_list = Provider.query.order_by(Provider.name.asc()).all()
    if current_user.role != "admin":
        form.provider_id.data = issue.provider_id

    if form.validate_on_submit():
        provider_id = current_user.provider_id if current_user.role != "admin" else form.provider_id.data
        client = db.session.get(Client, form.client_id.data)
        if not client or client.provider_id != provider_id:
            form.client_id.errors.append("العميل غير صالح لهذا المزود.")
        else:
            issue.provider_id = provider_id
            issue.client_id = form.client_id.data
            issue.description = form.description.data.strip()
            issue.status = form.status.data
            db.session.commit()
            flash("تم تحديث المشكلة.", "success")
            return redirect(url_for("issues"))

    selected_provider = form.provider_id.data if current_user.role == "admin" else current_user.provider_id
    clients_list = Client.query.filter_by(provider_id=selected_provider).order_by(Client.name.asc()).all() if selected_provider else []
    return render_template("issue_form.html", form=form, providers=providers_list, clients=clients_list, title="تعديل مشكلة")


@app.post("/issues/<int:issue_id>/delete")
@role_required("admin", "provider_manager")
def issue_delete(issue_id):
    issue = get_issue_or_404(issue_id)
    db.session.delete(issue)
    db.session.commit()
    flash("تم حذف المشكلة.", "success")
    return redirect(url_for("issues"))


# -------------------- CSV --------------------

@app.route("/clients/export.csv")
@login_required
def export_clients():
    query = Client.query
    if current_user.role != "admin":
        query = query.filter_by(provider_id=current_user.provider_id)
    rows = query.order_by(Client.name.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["الاسم", "البريد الإلكتروني", "الهاتف", "العنوان", "نوع الخدمة", "السرعة Mbps", "السعر الشهري USD", "المزود"])
    for client in rows:
        writer.writerow([
            client.name,
            client.email or "",
            client.phone or "",
            client.address or "",
            client.service_type or "",
            client.speed_mbps,
            f"{client.monthly_price:.2f}",
            client.provider.name if client.provider else "",
        ])

    data = io.BytesIO(output.getvalue().encode("utf-8-sig"))
    return send_file(
        data,
        mimetype="text/csv; charset=utf-8",
        as_attachment=True,
        download_name="clients.csv",
    )


@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403, message="ليس لديك صلاحية للوصول إلى هذه الصفحة."), 403


@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="الصفحة المطلوبة غير موجودة."), 404


def initialize_database():
    with app.app_context():
        with db.engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        db.create_all()
        admin = User.query.filter_by(username="admin").first()
        if not admin:
            admin = User(
                username="admin",
                password_hash=generate_password_hash("admin123"),
                role="admin",
                is_active=True,
            )
            db.session.add(admin)
            db.session.commit()


if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)
