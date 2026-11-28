// lint -> test -> build images -> scan -> push -> helm lint/template
pipeline {
  agent any
  options { timestamps(); timeout(time: 45, unit: 'MINUTES'); disableConcurrentBuilds() }
  environment {
    REGISTRY = 'registry.example.com/zerohop'
    TAG = "${env.GIT_COMMIT?.take(12) ?: 'dev'}"
  }
  stages {
    stage('Lint') {
      parallel {
        stage('ml-service') {
          agent { docker { image 'python:3.12-slim'; reuseNode true } }
          steps { dir('ml-service') { sh 'pip install -q -e ".[dev]" && ruff check .' } }
        }
        stage('web') {
          agent { docker { image 'node:20-alpine'; reuseNode true } }
          steps { dir('web') { sh 'npm ci --no-audit --no-fund && npm run lint' } }
        }
      }
    }
    stage('Test') {
      parallel {
        stage('ml-service') {
          agent { docker { image 'python:3.12-slim'; reuseNode true } }
          steps { dir('ml-service') { sh 'pip install -q -e ".[dev]" && python -m zerohop_ml.ml.train && pytest -q --junitxml=target/pytest.xml' } }
          post { always { junit allowEmptyResults: true, testResults: 'ml-service/target/pytest.xml' } }
        }
        stage('triage-service') {
          agent { docker { image 'eclipse-temurin:21-jdk'; reuseNode true } }
          steps { dir('triage-service') { sh './mvnw -B verify' } }
          post {
            always {
              junit 'triage-service/target/surefire-reports/*.xml, triage-service/target/failsafe-reports/*.xml'
              archiveArtifacts artifacts: 'triage-service/target/site/jacoco/**', allowEmptyArchive: true
            }
          }
        }
        stage('web') {
          agent { docker { image 'node:20-alpine'; reuseNode true } }
          steps { dir('web') { sh 'npm ci --no-audit --no-fund && npm test && npm run build && npm run size' } }
        }
      }
    }
    stage('Build images') {
      steps {
        sh 'docker build -f ml-service/Dockerfile -t $REGISTRY/ml-service:$TAG .'
        sh 'docker build -f triage-service/Dockerfile -t $REGISTRY/triage-service:$TAG .'
        sh 'docker build -f web/Dockerfile -t $REGISTRY/web:$TAG .'
      }
    }
    stage('Scan') {
      steps {
        sh '''
          for img in ml-service triage-service web; do
            trivy image --exit-code 1 --severity CRITICAL,HIGH --ignore-unfixed $REGISTRY/$img:$TAG
          done
        '''
      }
    }
    stage('Push') {
      when { branch 'main' }
      steps {
        withCredentials([usernamePassword(credentialsId: 'zerohop-registry', usernameVariable: 'U', passwordVariable: 'P')]) {
          sh 'echo "$P" | docker login registry.example.com -u "$U" --password-stdin'
          sh 'for img in ml-service triage-service web; do docker push $REGISTRY/$img:$TAG; done'
        }
      }
    }
    stage('Helm lint') {
      agent { docker { image 'alpine/helm:3.16.2'; reuseNode true; args '--entrypoint=' } }
      steps {
        sh 'mkdir -p deploy/helm/zerohop/files && cp contracts/taxonomy.json deploy/helm/zerohop/files/'
        sh 'helm lint deploy/helm/zerohop && helm template zerohop deploy/helm/zerohop --set image.tag=$TAG > /dev/null'
      }
    }
  }
}
