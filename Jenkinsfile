// GeoNetMap Declarative CI/CD Pipeline
// Author: Lemuel Bariuad (QA / Testing Engineer & CI/CD Specialist)
// Course: IT26210 (DEVASC) — System Integration and Architecture

pipeline {
    agent any

    environment {
        PYTHON_BIN = "python3"
        VENV_DIR   = ".jenkins-venv"
        GIT_BRANCH_NAME = "${env.BRANCH_NAME ?: 'main'}"
    }

    triggers {
        // Triggered automatically via GitHub Webhook (or fallback poll every 5 min)
        githubPush()
        pollSCM('H/5 * * * *')
    }

    stages {
        stage('1. Checkout SCM') {
            steps {
                echo "Checking out GeoNetMap repository from GitHub..."
                checkout scm
                script {
                    env.SHORT_COMMIT = sh(
                        script: 'git rev-parse --short HEAD || echo "local"',
                        returnStdout: true
                    ).trim()
                }
            }
        }

        stage('2. Environment Setup') {
            steps {
                echo "Provisioning isolated Python virtual environment..."
                sh '''
                    ${PYTHON_BIN} -m venv ${VENV_DIR}
                    ${VENV_DIR}/bin/pip install --upgrade pip
                    ${VENV_DIR}/bin/pip install -r requirements.txt
                '''
            }
        }

        stage('3. Static Code Quality (Lint)') {
            steps {
                echo "Running PEP 8 static analysis with flake8..."
                sh '''
                    ${VENV_DIR}/bin/flake8 geonetmap tests cli.py run.py
                '''
            }
        }

        stage('4. Automated Unit & Integration Tests') {
            steps {
                echo "Executing Python unittest/pytest suite with JUnit XML & coverage..."
                sh '''
                    ${VENV_DIR}/bin/pytest -v \
                        --junitxml=reports/junit-results.xml \
                        --cov=geonetmap \
                        --cov-report=term-missing \
                        --cov-report=xml:reports/coverage.xml
                '''
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'reports/junit-results.xml'
                }
            }
        }

        stage('5. Build & Smoke Verification') {
            steps {
                echo "Validating Flask app factory and RFC 8343 NETCONF XML parser..."
                sh '''
                    ${VENV_DIR}/bin/python -c "from geonetmap.app import create_app; app = create_app(); print('Flask routes:', len(list(app.url_map.iter_rules())))"
                    ${VENV_DIR}/bin/python cli.py netconf --mode simulator
                    ${VENV_DIR}/bin/python cli.py cidr 192.168.10.0/24
                '''
            }
        }
    }

    post {
        success {
            echo "Pipeline PASSED! Dispatching Webex Teams build notification..."
            sh '''
                ${VENV_DIR}/bin/python cli.py webex-ci \
                    --status SUCCESS \
                    --branch "${GIT_BRANCH_NAME}" \
                    --commit "${SHORT_COMMIT}" \
                    --build-number "${BUILD_NUMBER}" \
                    --summary "All flake8 lint checks, pytest unit tests, and NETCONF smoke tests passed."
            '''
        }
        failure {
            echo "Pipeline FAILED! Alerting engineering team via Webex Teams..."
            sh '''
                ${VENV_DIR}/bin/python cli.py webex-ci \
                    --status FAILURE \
                    --branch "${GIT_BRANCH_NAME}" \
                    --commit "${SHORT_COMMIT}" \
                    --build-number "${BUILD_NUMBER}" \
                    --summary "Build failed in Jenkins CI. Review console logs and JUnit test report."
            '''
        }
        always {
            archiveArtifacts artifacts: 'reports/*.xml', allowEmptyArchive: true
        }
    }
}
