from flask import Flask, request, jsonify
import mysql.connector
import os
from datetime import datetime

app = Flask(__name__)


def get_db():
    return mysql.connector.connect(
        host=os.environ["DB_HOST"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        port=3306,
        connection_timeout=5
    )


@app.errorhandler(mysql.connector.Error)
def database_error(error):
    app.logger.warning("Database operation failed: %s", type(error).__name__)
    return jsonify({"message": "Database unavailable"}), 503


@app.route("/api/health", methods=["GET"])
def health():
    db = get_db()
    try:
        cursor = db.cursor()
        try:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        finally:
            cursor.close()
    finally:
        db.close()
    return jsonify({"status": "healthy"}), 200


@app.route("/api/appointments", methods=["POST"])
def book_appointment():
    data = request.get_json(silent=True)
    required = ["name", "phone", "doctor", "date", "time"]
    if not isinstance(data, dict) or not all(
        isinstance(data.get(field), str) and data[field].strip()
        for field in required
    ):
        return jsonify({"message": "All fields are required"}), 400
    data = {field: data[field].strip() for field in required}
    if len(data["name"]) > 100 or len(data["phone"]) > 20 or len(data["doctor"]) > 100:
        return jsonify({"message": "Input exceeds allowed length"}), 400
    try:
        datetime.strptime(data["date"] + " " + data["time"], "%Y-%m-%d %H:%M")
    except ValueError:
        return jsonify({"message": "Invalid date or time"}), 400

    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("""
            INSERT INTO appointments
            (name, phone, doctor, appointment_date, appointment_time)
            VALUES (%s, %s, %s, %s, %s)
        """, (data["name"], data["phone"], data["doctor"], data["date"], data["time"]))
        db.commit()
        return jsonify({"message": "Appointment booked successfully", "id": cursor.lastrowid}), 201
    except mysql.connector.IntegrityError:
        db.rollback()
        return jsonify({"message": "Doctor already booked for this slot"}), 409
    finally:
        cursor.close()
        db.close()


@app.route("/api/appointments", methods=["GET"])
def view_appointments():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT id, name, doctor, appointment_date, appointment_time
            FROM appointments ORDER BY id DESC
        """)
        return jsonify([
            {
                "id": row["id"],
                "name": row["name"],
                "doctor": row["doctor"],
                "date": str(row["appointment_date"]),
                "time": str(row["appointment_time"])
            }
            for row in cursor.fetchall()
        ])
    finally:
        cursor.close()
        db.close()


@app.route("/api/appointments/<int:id>", methods=["DELETE"])
def cancel_appointment(id):
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("DELETE FROM appointments WHERE id = %s", (id,))
        deleted = cursor.rowcount
        db.commit()
        if deleted == 0:
            return jsonify({"message": "Appointment not found"}), 404
        return jsonify({"message": "Appointment cancelled successfully"})
    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
