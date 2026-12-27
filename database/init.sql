CREATE DATABASE IF NOT EXISTS hospital;

USE hospital;

CREATE TABLE IF NOT EXISTS appointments (

    id INT AUTO_INCREMENT PRIMARY KEY,

    name VARCHAR(100) NOT NULL,

    phone VARCHAR(20) NOT NULL,

    doctor VARCHAR(150) NOT NULL,

    appointment_date DATE NOT NULL,

    appointment_time TIME NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE KEY doctor_slot (
        doctor,
        appointment_date,
        appointment_time
    )
);
