pipeline {
    agent any

    environment {
        DOCKERHUB_CREDENTIALS = credentials('dockerhub-credentials')
        DOCKERHUB_USERNAME    = "${DOCKERHUB_CREDENTIALS_USR}"
        IMAGE_TAG             = "${env.BUILD_NUMBER}"
        K8S_NAMESPACE         = "diet-optimizer"
        PYTHON_BIN            = "python3"
        VENV_DIR              = ".venv-ci"
    }

    stages {
        stage('1. GitHub Checkout') {
            steps {
                checkout scm
                sh 'git log -1 --oneline'
            }
        }

        stage('2. Build Individual Microservices') {
            steps {
                sh '''
                    ${PYTHON_BIN} -m venv ${VENV_DIR}
                    . ${VENV_DIR}/bin/activate
                    pip install --upgrade pip
                    pip install -r services/food-service/requirements.txt
                    pip install -r services/optimizer-service/requirements.txt
                    pip install -r services/history-service/requirements.txt
                    pip install -r requirements-dev.txt
                    python -m py_compile \
                        services/food-service/app.py \
                        services/optimizer-service/app.py \
                        services/optimizer-service/GA.py \
                        services/optimizer-service/CSP.py \
                        services/history-service/app.py
                '''
            }
        }

        stage('3. Run Unit Tests') {
            steps {
                sh '''
                    . ${VENV_DIR}/bin/activate
                    mkdir -p reports
                    pytest tests/unit -v --junitxml=reports/unit-tests.xml
                '''
            }
        }

        stage('4. Build Docker Images') {
            steps {
                sh '''
                    docker build -t ${DOCKERHUB_USERNAME}/diet-food-service:${IMAGE_TAG} \
                        -t ${DOCKERHUB_USERNAME}/diet-food-service:latest \
                        ./services/food-service

                    docker build -t ${DOCKERHUB_USERNAME}/diet-optimizer-service:${IMAGE_TAG} \
                        -t ${DOCKERHUB_USERNAME}/diet-optimizer-service:latest \
                        ./services/optimizer-service

                    docker build -t ${DOCKERHUB_USERNAME}/diet-history-service:${IMAGE_TAG} \
                        -t ${DOCKERHUB_USERNAME}/diet-history-service:latest \
                        ./services/history-service

                    docker build -f gateway/Dockerfile \
                        -t ${DOCKERHUB_USERNAME}/diet-gateway:${IMAGE_TAG} \
                        -t ${DOCKERHUB_USERNAME}/diet-gateway:latest \
                        .
                '''
            }
        }

        stage('5. Push Images to DockerHub') {
            steps {
                sh '''
                    echo "${DOCKERHUB_CREDENTIALS_PSW}" | docker login -u "${DOCKERHUB_CREDENTIALS_USR}" --password-stdin

                    for svc in diet-food-service diet-optimizer-service diet-history-service diet-gateway; do
                        docker push ${DOCKERHUB_USERNAME}/${svc}:${IMAGE_TAG}
                        docker push ${DOCKERHUB_USERNAME}/${svc}:latest
                    done
                '''
            }
        }

        stage('6. Deploy to Minikube') {
            steps {
                sh '''
                    kubectl apply -f k8s/namespace.yaml
                    kubectl apply -f k8s/configmap.yaml
                    kubectl apply -f k8s/mongodb-pv-pvc.yaml
                    kubectl apply -f k8s/mongodb.yaml

                    for manifest in food-service.yaml history-service.yaml optimizer-service.yaml gateway.yaml; do
                        sed "s|DOCKERHUB_USERNAME|${DOCKERHUB_USERNAME}|g; s|:latest|:${IMAGE_TAG}|g" k8s/${manifest} | kubectl apply -f -
                    done

                    kubectl apply -f k8s/hpa.yaml

                    kubectl rollout status deployment/mongo -n ${K8S_NAMESPACE} --timeout=180s
                    kubectl rollout status deployment/food-service -n ${K8S_NAMESPACE} --timeout=180s
                    kubectl rollout status deployment/history-service -n ${K8S_NAMESPACE} --timeout=180s
                    kubectl rollout status deployment/optimizer-service -n ${K8S_NAMESPACE} --timeout=180s
                    kubectl rollout status deployment/gateway -n ${K8S_NAMESPACE} --timeout=180s
                '''
            }
        }

        stage('7. Selenium Functional Testing') {
            steps {
                sh '''
                    . ${VENV_DIR}/bin/activate
                    APP_URL=$(minikube service gateway -n ${K8S_NAMESPACE} --url | head -n 1)
                    echo "Running Selenium functional tests against: ${APP_URL}"
                    APP_URL="${APP_URL}" pytest tests/selenium -v --junitxml=reports/selenium-tests.xml
                '''
            }
        }

        stage('8. Publish Test Reports') {
            steps {
                junit allowEmptyResults: false, testResults: 'reports/*.xml'
            }
        }

        stage('9. Cleanup') {
            steps {
                sh '''
                    docker logout || true
                    rm -rf ${VENV_DIR}
                    docker image prune -f || true
                '''
            }
        }
    }

    post {
        always {
            sh 'docker logout || true'
            junit allowEmptyResults: true, testResults: 'reports/*.xml'
        }
    }
}
