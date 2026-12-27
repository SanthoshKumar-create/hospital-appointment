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


@app.route("/api/health", methods=["GET"])
def health():

    db = get_db()
    db.close()

    return jsonify({"status": "healthy"})


@app.route("/api/appointments", methods=["POST"])
def book_appointment():

    data = request.get_json(silent=True) or {}

    required = ["name", "phone", "doctor", "date", "time"]

    if not all(data.get(field) for field in required):

        return jsonify({
            "message": "All fields are required"
        }), 400

    try:
        datetime.strptime(
            data["date"] + " " + data["time"],
            "%Y-%m-%d %H:%M"
        )
    except ValueError:
        return jsonify({
            "message": "Invalid date or time"
        }), 400

    db = get_db()
    cursor = db.cursor()

    try:

        query = """
            INSERT INTO appointments
            (name, phone, doctor, appointment_date,
             appointment_time)
            VALUES (%s, %s, %s, %s, %s)
        """

        cursor.execute(query, (
            data["name"],
            data["phone"],
            data["doctor"],
            data["date"],
            data["time"]
        ))

        db.commit()

        return jsonify({
            "message": "Appointment booked successfully"
        }), 201

    except mysql.connector.IntegrityError:

        return jsonify({
            "message": "Doctor is already booked for this slot"
        }), 409

    finally:

        cursor.close()
        db.close()


@app.route("/api/appointments", methods=["GET"])
def view_appointments():

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT id, name, doctor,
               appointment_date,
               appointment_time
        FROM appointments
        ORDER BY id DESC
    """)

    rows = cursor.fetchall()

    appointments = []

    for row in rows:

        appointments.append({
            "id": row["id"],
            "name": row["name"],
            "doctor": row["doctor"],
            "date": str(row["appointment_date"]),
            "time": str(row["appointment_time"])
        })

    cursor.close()
    db.close()

    return jsonify(appointments)


@app.route("/api/appointments/<int:id>",
           methods=["DELETE"])
def cancel_appointment(id):

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "DELETE FROM appointments WHERE id = %s",
        (id,)
    )

    deleted = cursor.rowcount

    db.commit()
    cursor.close()
    db.close()

    if deleted == 0:

        return jsonify({
            "message": "Appointment not found"
        }), 404

    return jsonify({
        "message": "Appointment cancelled successfully"
    })


if __name__ == "__main__":

    app.run(host="0.0.0.0", port=5000)
