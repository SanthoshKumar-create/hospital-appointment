pipeline {

    agent any

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
    }

    environment {
        COMPOSE_PROJECT_NAME = 'hospital'
        DB_PASSWORD = credentials('hospital-db-password')
        MYSQL_ROOT_PASSWORD = credentials('hospital-root-password')
    }

    stages {

        stage('Git Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Validate Docker Compose') {
            steps {
                sh 'docker compose config --quiet'
            }
        }

        stage('Build Docker Images') {
            steps {
                sh 'docker compose build'
            }
        }

        stage('Deploy Containers') {
            steps {
                sh 'docker compose up -d --remove-orphans'
            }
        }

        stage('Health Check') {
            steps {
                sh '''
                    curl -f --retry 20 \
                    --retry-delay 5 \
                    --retry-all-errors \
                    http://localhost/api/health
                '''
            }
        }

        stage('Verify Containers') {
            steps {
                sh 'docker compose ps'
            }
        }
    }

    post {
        success {
            echo 'Hospital Application Deployed Successfully!'
        }

        failure {
            echo 'Deployment Failed!'
            sh 'docker compose logs --tail=50 || true'
        }
    }
}
