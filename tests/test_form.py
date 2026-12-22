from io import BytesIO

from flask import json
from flask import request
import pytest
from wtforms import BooleanField
from wtforms import FileField
from wtforms import HiddenField
from wtforms import IntegerField
from wtforms import SelectMultipleField
from wtforms import StringField
from wtforms.validators import DataRequired
from wtforms.widgets import HiddenInput

from flask_wtf import FlaskForm


class BasicForm(FlaskForm):
    class Meta:
        csrf = False

    name = StringField(validators=[DataRequired()])
    avatar = FileField()


def test_populate_from_form(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm()
        assert form.name.data == "form"

    client.post("/", data={"name": "form"})


def test_populate_from_files(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm()
        assert form.avatar.data is not None
        assert form.avatar.data.filename == "flask.png"

    client.post("/", data={"name": "files", "avatar": (BytesIO(), "flask.png")})


def test_populate_from_json(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm()
        assert form.name.data == "json"

    client.post("/", data=json.dumps({"name": "json"}), content_type="application/json")


def test_populate_manually(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm(request.args)
        assert form.name.data == "args"

    client.post("/", query_string={"name": "args"})


def test_populate_none(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm(None)
        assert form.name.data is None

    client.post("/", data={"name": "ignore"})


def test_validate_on_submit(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = BasicForm()
        assert form.is_submitted()
        assert not form.validate_on_submit()
        assert "name" in form.errors

    client.post("/")


def test_no_validate_on_get(app, client):
    @app.route("/", methods=["GET", "POST"])
    def index():
        form = BasicForm()
        assert not form.validate_on_submit()
        assert "name" not in form.errors

    client.get("/")


def test_hidden_tag(req_ctx):
    class F(BasicForm):
        class Meta:
            csrf = True

        key = HiddenField()
        count = IntegerField(widget=HiddenInput())

    f = F()
    out = f.hidden_tag()
    assert all(x in out for x in ("csrf_token", "count", "key"))
    assert "avatar" not in out
    assert "csrf_token" not in f.hidden_tag("count", "key")


def test_set_default_message_language(app, client):
    @app.route("/default", methods=["POST"])
    def default():
        form = BasicForm()
        assert not form.validate_on_submit()
        assert "This field is required." in form.name.errors

    @app.route("/es", methods=["POST"])
    def es():
        app.config["WTF_I18N_ENABLED"] = False

        class MyBaseForm(FlaskForm):
            class Meta:
                csrf = False
                locales = ["es"]

        class NameForm(MyBaseForm):
            name = StringField(validators=[DataRequired()])

        form = NameForm()
        assert form.meta.locales == ["es"]
        assert not form.validate_on_submit()
        assert "Este campo es obligatorio." in form.name.errors

    client.post("/default", data={"name": "  "})
    client.post("/es", data={"name": "  "})


class JsonForm(FlaskForm):
    class Meta:
        csrf = False

    name = StringField(validators=[DataRequired()])
    admin = BooleanField()
    age = IntegerField()
    tags = SelectMultipleField(choices=["a", "b"])


@pytest.mark.parametrize("body", ['["name"]', '"name"', "42", "null"])
def test_populate_from_json_non_object(app, client, body):
    @app.route("/", methods=["POST"])
    def index():
        form = JsonForm()
        assert not form.validate()
        assert "name" in form.errors
        return ""

    response = client.post("/", data=body, content_type="application/json")
    assert response.status_code == 200


def test_populate_from_json_null_and_nested(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = JsonForm()
        assert form.admin.data is False
        assert not form.validate()
        assert "name" in form.errors
        return ""

    client.post(
        "/",
        data=json.dumps({"name": {"$gt": ""}, "admin": None}),
        content_type="application/json",
    )


def test_populate_from_json_scalars_and_list(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = JsonForm()
        assert form.validate()
        assert form.name.data == "json"
        assert form.admin.data is True
        assert form.age.data == 3
        assert form.tags.data == ["a", "b"]
        return ""

    client.post(
        "/",
        data=json.dumps(
            {"name": "json", "admin": True, "age": 3, "tags": ["a", "b"]}
        ),
        content_type="application/json",
    )


def test_populate_from_json_fractional_integer(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = JsonForm()
        assert not form.validate()
        assert "age" in form.errors
        return ""

    client.post(
        "/",
        data=json.dumps({"name": "json", "age": 3.9}),
        content_type="application/json",
    )


def test_populate_from_json_zero(app, client):
    @app.route("/", methods=["POST"])
    def index():
        form = JsonForm()
        assert form.validate()
        assert form.admin.data is False
        assert form.age.data == 0
        return ""

    client.post(
        "/",
        data=json.dumps({"name": "json", "admin": 0, "age": 0}),
        content_type="application/json",
    )
