pipeline {
  agent any
  options { timeout(time: 20, unit: 'MINUTES'); disableConcurrentBuilds() }
  stages {
    stage('Prerequisites') {
      steps {
        sh 'java -version && mvn -version && node --version'
      }
    }
    stage('Synthetic test service') {
      steps {
        sh '''
          node tools/serve.cjs > sandbox.log 2>&1 &
          echo $! > sandbox.pid
          for i in $(seq 1 30); do
            curl -fsS "http://127.0.0.1:4173/api/lab?action=health" && exit 0
            sleep 1
          done
          exit 1
        '''
      }
    }
    stage('Chrome + API') {
      steps { dir('automation') { sh 'mvn -B clean test -Dbrowser=chrome' } }
      post { always { junit allowEmptyResults: true, testResults: 'automation/target/surefire-reports/*.xml'; archiveArtifacts artifacts: 'automation/target/**/*', allowEmptyArchive: true } }
    }
    stage('Firefox + API') {
      steps { dir('automation') { sh 'mvn -B clean test -Dbrowser=firefox' } }
      post { always { junit allowEmptyResults: true, testResults: 'automation/target/surefire-reports/*.xml'; archiveArtifacts artifacts: 'automation/target/**/*', allowEmptyArchive: true } }
    }
    stage('SQL validation') {
      steps { sh 'node tools/run_db_checks.cjs' }
    }
  }
  post { always { sh 'test ! -f sandbox.pid || kill "$(cat sandbox.pid)" || true'; archiveArtifacts artifacts: 'sandbox.log', allowEmptyArchive: true } }
}
