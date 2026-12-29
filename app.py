"""Job Tracker API: Flask + SQLAlchemy + SQLite."""
import os
from datetime import date, datetime, timezone
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_

db = SQLAlchemy()
STATUSES = {"applied", "screening", "interview", "offer", "rejected", "withdrawn"}


class Application(db.Model):
    __tablename__ = "applications"
    id = db.Column(db.Integer, primary_key=True)
    company = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="applied")
    location = db.Column(db.String(120), default="")
    applied_on = db.Column(db.Date, default=date.today)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {"id": self.id, "company": self.company, "role": self.role,
                "status": self.status, "location": self.location,
                "applied_on": self.applied_on.isoformat() if self.applied_on else None,
                "notes": self.notes}


def _normalize_status(value):
    return value.strip().lower() if isinstance(value, str) else value


def _validate(data, partial=False):
    errors = {}
    for field in ("company", "role"):
        if (not partial or field in data) and not str(data.get(field, "")).strip():
            errors[field] = "required"
    if "status" in data and _normalize_status(data["status"]) not in STATUSES:
        errors["status"] = f"must be one of {sorted(STATUSES)}"
    if "applied_on" in data:
        try:
            date.fromisoformat(data["applied_on"])
        except (TypeError, ValueError):
            errors["applied_on"] = "use YYYY-MM-DD"
    return errors


def create_app(config=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///jobs.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    if config:
        app.config.update(config)
    db.init_app(app)
    with app.app_context():
        db.create_all()

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.post("/applications")
    def create_application():
        data = request.get_json(silent=True) or {}
        errors = _validate(data)
        if errors:
            return jsonify(errors=errors), 422
        item = Application(company=data["company"].strip(), role=data["role"].strip(),
                           status=_normalize_status(data.get("status", "applied")),
                           location=data.get("location", ""), notes=data.get("notes", ""))
        if data.get("applied_on"):
            try:
                item.applied_on = date.fromisoformat(data["applied_on"])
            except ValueError:
                return jsonify(errors={"applied_on": "use YYYY-MM-DD"}), 422
        db.session.add(item)
        db.session.commit()
        return jsonify(item.to_dict()), 201

    @app.get("/applications")
    def list_applications():
        query = Application.query
        if request.args.get("status"):
            query = query.filter_by(status=request.args["status"])
        if request.args.get("company"):
            query = query.filter(Application.company.ilike(f"%{request.args['company']}%"))
        if request.args.get("q"):
            term = f"%{request.args['q']}%"
            query = query.filter(or_(Application.company.ilike(term), Application.role.ilike(term)))
        items = query.order_by(Application.applied_on.desc(), Application.id.desc()).all()
        return jsonify([i.to_dict() for i in items])

    @app.get("/applications/<int:item_id>")
    def get_application(item_id):
        return jsonify(db.get_or_404(Application, item_id).to_dict())

    @app.patch("/applications/<int:item_id>")
    def update_application(item_id):
        item = db.get_or_404(Application, item_id)
        data = request.get_json(silent=True) or {}
        errors = _validate(data, partial=True)
        if errors:
            return jsonify(errors=errors), 422
        for field in ("company", "role", "status", "location", "notes", "applied_on"):
            if field in data:
                value = date.fromisoformat(data[field]) if field == "applied_on" else data[field]
                setattr(item, field, _normalize_status(value) if field == "status" else value)
        db.session.commit()
        return jsonify(item.to_dict())

    @app.delete("/applications/<int:item_id>")
    def delete_application(item_id):
        item = db.get_or_404(Application, item_id)
        db.session.delete(item)
        db.session.commit()
        return "", 204

    @app.get("/stats")
    def stats():
        counts = {s: Application.query.filter_by(status=s).count() for s in sorted(STATUSES)}
        return jsonify(total=sum(counts.values()), by_status=counts)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
