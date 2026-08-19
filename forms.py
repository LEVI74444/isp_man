from datetime import date
from flask_wtf import FlaskForm
from wtforms import (
    StringField, PasswordField, SubmitField, SelectField, TextAreaField,
    DecimalField, IntegerField, FloatField
)
from wtforms.fields import DateField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional, EqualTo


class LoginForm(FlaskForm):
    username = StringField("اسم المستخدم", validators=[DataRequired(), Length(max=80)])
    password = PasswordField("كلمة المرور", validators=[DataRequired()])
    submit = SubmitField("تسجيل الدخول")


class ProviderForm(FlaskForm):
    name = StringField("اسم المزود", validators=[DataRequired(), Length(max=150)])
    email = StringField("البريد الإلكتروني", validators=[Optional(), Email(), Length(max=120)])
    phone = StringField("الهاتف", validators=[Optional(), Length(max=50)])
    address = StringField("العنوان", validators=[Optional(), Length(max=250)])
    subscription_expiry = DateField("تاريخ انتهاء الاشتراك", validators=[Optional()])
    username = StringField("اسم مستخدم مدير المزود", validators=[DataRequired(), Length(min=3, max=80)])
    password = PasswordField(
        "كلمة مرور مدير المزود",
        validators=[Optional(), Length(min=6, max=128)],
        description="مطلوبة عند إنشاء المزود، واختيارية عند التعديل."
    )
    submit = SubmitField("حفظ")


class ClientForm(FlaskForm):
    provider_id = SelectField("المزود", coerce=int, validators=[DataRequired()])
    name = StringField("اسم العميل", validators=[DataRequired(), Length(max=150)])
    email = StringField("البريد الإلكتروني", validators=[Optional(), Email(), Length(max=120)])
    phone = StringField("الهاتف", validators=[Optional(), Length(max=50)])
    address = StringField("العنوان", validators=[Optional(), Length(max=300)])
    service_type = StringField("نوع الخدمة", validators=[Optional(), Length(max=100)])
    speed_mbps = FloatField("السرعة Mbps", validators=[DataRequired(), NumberRange(min=0)])
    monthly_price = DecimalField("السعر الشهري USD", validators=[DataRequired(), NumberRange(min=0)], places=2)
    submit = SubmitField("حفظ")


class BillForm(FlaskForm):
    provider_id = SelectField("المزود", coerce=int, validators=[DataRequired()])
    client_id = SelectField("العميل", coerce=int, validators=[DataRequired()])
    amount = DecimalField("المبلغ USD", validators=[DataRequired(), NumberRange(min=0)], places=2)
    month = SelectField(
        "الشهر",
        coerce=int,
        choices=[(i, str(i)) for i in range(1, 13)],
        validators=[DataRequired()]
    )
    year = IntegerField("السنة", validators=[DataRequired(), NumberRange(min=2000, max=2100)])
    payment_status = SelectField(
        "حالة الدفع",
        choices=[("paid", "مدفوعة"), ("unpaid", "غير مدفوعة")],
        validators=[DataRequired()]
    )
    submit = SubmitField("حفظ")


class IssueForm(FlaskForm):
    provider_id = SelectField("المزود", coerce=int, validators=[DataRequired()])
    client_id = SelectField("العميل", coerce=int, validators=[DataRequired()])
    description = TextAreaField("وصف المشكلة", validators=[DataRequired(), Length(max=5000)])
    status = SelectField(
        "الحالة",
        choices=[
            ("open", "مفتوحة"),
            ("in_progress", "قيد المعالجة"),
            ("closed", "مغلقة"),
        ],
        validators=[DataRequired()]
    )
    submit = SubmitField("حفظ")


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField("كلمة المرور الحالية", validators=[DataRequired()])
    new_password = PasswordField("كلمة المرور الجديدة", validators=[DataRequired(), Length(min=6, max=128)])
    confirm_password = PasswordField(
        "تأكيد كلمة المرور الجديدة",
        validators=[DataRequired(), EqualTo("new_password", message="كلمتا المرور غير متطابقتين.")]
    )
    submit = SubmitField("تغيير كلمة المرور")
