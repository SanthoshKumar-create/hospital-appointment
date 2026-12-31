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
                    for i in $(seq 1 30); do
                        if curl -fsS --max-time 5 http://localhost/api/health; then
                            exit 0
                        fi
                        sleep 5
                    done
                    exit 1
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
        }

        always {
            echo 'Pipeline Execution Completed!'
        }
    }
}
