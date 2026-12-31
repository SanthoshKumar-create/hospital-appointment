// Single-EC2 Docker Compose + Ansible CI/CD pipeline.

pipeline {
    agent any

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
        timeout(time: 35, unit: 'MINUTES')
    }

    environment {
        COMPOSE_PROJECT_NAME = 'hospital'
    }

    stages {

        stage('Git Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Preflight') {
            steps {
                sh '''
                    docker version
                    docker compose version
                    docker buildx version
                    ansible-playbook --version

                    test -f frontend/Dockerfile
                    test -f backend/Dockerfile
                    test -f database/init.sql

                    ansible-playbook -i ansible/inventory.ini ansible/deploy.yml --syntax-check

                    ansible -i ansible/inventory.ini hospital -m ping
                '''
            }
        }

        stage('Validate Docker Compose') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'hospital-db-password',
                        usernameVariable: 'DB_USERNAME',
                        passwordVariable: 'DB_PASSWORD'
                    ),
                    usernamePassword(
                        credentialsId: 'hospital-root-password',
                        usernameVariable: 'MYSQL_ROOT_USER',
                        passwordVariable: 'MYSQL_ROOT_PASSWORD'
                    )
                ]) {
                    sh 'docker compose config --quiet'
                }
            }
        }

        stage('Build Docker Images') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'hospital-db-password',
                        usernameVariable: 'DB_USERNAME',
                        passwordVariable: 'DB_PASSWORD'
                    ),
                    usernamePassword(
                        credentialsId: 'hospital-root-password',
                        usernameVariable: 'MYSQL_ROOT_USER',
                        passwordVariable: 'MYSQL_ROOT_PASSWORD'
                    )
                ]) {
                    sh 'docker compose build'
                }
            }
        }

        stage('Deploy Using Ansible') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'hospital-db-password',
                        usernameVariable: 'DB_USERNAME',
                        passwordVariable: 'DB_PASSWORD'
                    ),
                    usernamePassword(
                        credentialsId: 'hospital-root-password',
                        usernameVariable: 'MYSQL_ROOT_USER',
                        passwordVariable: 'MYSQL_ROOT_PASSWORD'
                    )
                ]) {
                    sh '''
                        ansible-playbook \
                        -i ansible/inventory.ini \
                        ansible/deploy.yml
                    '''
                }
            }
        }

        stage('Health Check') {
            steps {
                sh '''
                    for i in $(seq 1 30); do
                        if curl -fsS --max-time 5 http://127.0.0.1/api/health &&
                           curl -fsS --max-time 5 http://127.0.0.1/api/appointments >/dev/null; then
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
                withCredentials([
                    usernamePassword(
                        credentialsId: 'hospital-db-password',
                        usernameVariable: 'DB_USERNAME',
                        passwordVariable: 'DB_PASSWORD'
                    ),
                    usernamePassword(
                        credentialsId: 'hospital-root-password',
                        usernameVariable: 'MYSQL_ROOT_USER',
                        passwordVariable: 'MYSQL_ROOT_PASSWORD'
                    )
                ]) {
                    sh 'docker compose ps'
                }
            }
        }
    }

    post {

        success {
            echo 'Hospital Application Deployed Successfully using Ansible!'
        }

        failure {
            echo 'Deployment Failed! Inspect the first failing stage.'
        }

        always {
            echo 'Pipeline Execution Completed!'
        }
    }
}
