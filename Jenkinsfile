// Uses Declarative syntax to run commands inside a container.
pipeline {
    agent {
        kubernetes {
            // Define any agents required for this pipeline
            yamlFile 'kubernetesAgents.yaml'
        }
    }
    environment {
        // Name
        NAME = 'unified-origin'
        // Generally useful environment variables
        KUBECONFIG = credentials('kubeconfig')
        REGISTRY_TOKEN = credentials('gitlab-registry-operations')
        GIT_COMMIT = sh(returnStdout: true, script: 'git rev-parse HEAD').trim()
        CHART_CREDS = credentials('chartmuseum')
        CHART_REPO = "http://$CHART_CREDS_USR:$CHART_CREDS_PSW@$CHART_REPO_URL"
        UspLicenseKey = credentials('development-license.key')
        // Get version from SVN commit
        SVN_TOKEN = credentials('svn-dude')
        DEV_JENKINS_OPS_USER = credentials('dev-jenkins-ops-user')
        LAST_STABLE_SVN = sh(returnStdout:true, script: """
            curl --silent -X POST --user $DEV_JENKINS_OPS_USER "https://build.internal.unified-streaming.com/job/deploy-artifact/lastStableBuild/injectedEnvVars/export/" | \
            grep "SVN_REVISION_SOURCE" | \
            awk -F "=" '{print \$2}'
        """).trim()
        ACTUAL_SVN_COMMIT = "${params.SVN_COMMIT.isEmpty() ? env.LAST_STABLE_SVN : params.SVN_COMMIT}"
        SVN_VERSION = sh(returnStdout:true, script: """
            svn cat --username $SVN_TOKEN_USR --password $SVN_TOKEN_PSW \
                http://svn-source.internal.unified-streaming.com/svn/trunk/mp4split/src/mod_streaming_export.h@$ACTUAL_SVN_COMMIT | \
                sed -n -e "/X_MOD_SMOOTH_STREAMING_VERSION/{s/.*\\"version=\\(.*\\)\\".*/\\1/;p}"
        """).trim()
        // Check if we are running from a branch or trying to build a specific release
        RELEASE_OR_BRANCH = "${params.RELEASE_TYPE.isEmpty() ? env.BRANCH_NAME : params.RELEASE_TYPE}"
        // if building a specific release install that version, otherwise use calculated one from SVN
        // can also explicitly set to 1 to always install the newest available 1.x.y version
        VERSION = "${params.RELEASE_VERSION.isEmpty() ? env.SVN_VERSION : params.RELEASE_VERSION}"
        // Different APK repos to install from depending on version
        TRUNK_REPO = "http://artifact.internal.unified-streaming.com/$ACTUAL_SVN_COMMIT/apk/alpine/"
        BETA_REPO = 'https://beta.apk.unified-streaming.com/alpine/'
        REPO = "${params.RELEASE_TYPE.isEmpty() ? env.TRUNK_REPO : env.BETA_REPO}"
        // Ubuntu repos
        UBUNTU_TRUNK_REPO = "http://artifact.internal.unified-streaming.com/$ACTUAL_SVN_COMMIT/apt"
        UBUNTU_BETA_REPO = 'https://beta.apt.unified-streaming.com/'
        UBUNTU_REPO = "${params.RELEASE_TYPE.isEmpty() ? env.UBUNTU_TRUNK_REPO : env.UBUNTU_BETA_REPO}"
        // Docker and Helm deployment stuff
        DOCKER_REPO_BASE = "$REGISTRY_URL/operations/base-images/$NAME"
        DOCKER_CACHE = "$DOCKER_REPO_BASE/cache"
        DOCKER_REPO = "$DOCKER_REPO_BASE/$RELEASE_OR_BRANCH"
        RELEASE_NAME = "$NAME"
        NAMESPACE = sh(returnStdout:true, script: """
            echo -n $RELEASE_NAME-$RELEASE_OR_BRANCH-$BUILD_ID |  sed "s/.*/\\L&/;s/[^a-z0-9\\-]/-/g"
            """).trim() // $BUILD_ID to prevent conflicts, sed to force lowercase and remove illegal characters
        // s3 storage config
        REMOTE_PATH = "ceph-s3"
        REMOTE_STORAGE_URL = "https://s3.internal.unified-streaming.com/vod2live/tears-of-steel/"
        S3_KEY = credentials('vod2live-s3-key')
        S3_REGION = "default"
        TEST_FILENAME = 'tears-of-steel.ism'
        // Publishing to GitHub and Docker Hub
        GITHUB_CREDENTIALS = 'jenkins-ssh-key-github'
        GITHUB_REPO = "github.com:unifiedstreaming/origin.git"
        DOCKER_HUB_REGISTRY_TOKEN = credentials('docker-hub')
        DOCKER_HUB_REGISTRY_URL = 'docker.io'
        DOCKER_HUB_REPO = "$DOCKER_HUB_REGISTRY_URL/unifiedstreaming/origin"
        // Alpine version
        DEFAULT_ALPINE_VERSION = "3.23"
        ACTUAL_ALPINE_VERSION = "${!params.ALPINEVERSION.isEmpty() ? params.ALPINEVERSION : env.DEFAULT_ALPINE_VERSION}"
        // Ubuntu version
        UBUNTU_VERSION = "jammy"
    }
    options {
        quietPeriod(30)
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }
    parameters {
        string(name: 'SVN_COMMIT', defaultValue: '', description: 'SVN commit ID to build')
        string(name: 'RELEASE_TYPE', defaultValue: '', description: 'Release types "beta" and "stable" trigger special outputs')
        string(name: 'RELEASE_VERSION', defaultValue: '', description: 'Build a specific release version')
        string(name: 'ALPINEVERSION', defaultValue: '', description: 'Alpine version to use')
    }
    triggers {
        GenericTrigger(
            genericRequestVariables: [
                [key: 'SVN_COMMIT', regexpFilter: ''],
                [key: 'RELEASE_TYPE', regexpFilter: ''],
                [key: 'RELEASE_VERSION', regexpFilter: ''],
                [key: 'ALPINEVERSION', regexpFilter: ''],
            ],
            token: getTriggerToken(),
            causeString: '''Triggered by webhook with:
            SVN_COMMIT: $SVN_COMMIT,
            RELEASE_TYPE: $RELEASE_TYPE,
            RELEASE_VERSION: $RELEASE_VERSION
            ALPINEVERSION: $ALPINEVERSION''',
            printContributedVariables: true,
            printPostContent: true,
            silentResponse: false
        )
    }
    stages {
        stage('Set build name') {
            // sets a different build name based on how the job is triggered
            steps {
                script {
                    currentBuild.displayName = "#${currentBuild.id} - ${!params.SVN_COMMIT.isEmpty() ? 'SVN ' + params.SVN_COMMIT : !params.RELEASE_TYPE.isEmpty() && !params.RELEASE_VERSION.isEmpty() ? params.RELEASE_TYPE + '/' + params.RELEASE_VERSION : 'git ' + env.GIT_COMMIT}"
                }
            }
        }
        stage('Build Ubuntu Docker image') {
            parallel {
                stage('amd64') {
                    steps {
                        container('kaniko') {
                            sh 'echo "{\\"auths\\":{\\"$REGISTRY_URL\\":{\\"username\\":\\"$REGISTRY_TOKEN_USR\\",\\"password\\":\\"$REGISTRY_TOKEN_PSW\\"}}}" > /kaniko/.docker/config.json'
                            sh """
                                /kaniko/executor \
                                    --cleanup \
                                    --ignore-path=/busybox \
                                    -f `pwd`/docker/origin-ubuntu/Dockerfile \
                                    -c `pwd`/docker/origin-ubuntu \
                                    --cache=false \
                                    --build-arg UBUNTUVERSION=$UBUNTU_VERSION \
                                    --build-arg DIST=$UBUNTU_VERSION \
                                    --build-arg VERSION=$VERSION \
                                    --build-arg REPO=$UBUNTU_REPO \
                                    --destination $DOCKER_REPO/$UBUNTU_VERSION-amd64:$VERSION \
                                    --destination $DOCKER_REPO/$UBUNTU_VERSION-amd64:$GIT_COMMIT \
                                    ${env.RELEASE_OR_BRANCH == 'trunk' ? '--destination $DOCKER_REPO/$UBUNTU_VERSION-amd64:$ACTUAL_SVN_COMMIT' : ''} \
                                    --destination $DOCKER_REPO/$UBUNTU_VERSION-amd64:latest \
                                && mkdir -p /workspace
                            """
                        }
                    }        
                }
                stage('arm64') {
                    agent {
                        kubernetes {
                            yamlFile 'kubernetesAgents-arm64.yaml'
                        }
                    }
                    steps {
                        container('kaniko-arm64') {
                            sh 'echo "{\\"auths\\":{\\"$REGISTRY_URL\\":{\\"username\\":\\"$REGISTRY_TOKEN_USR\\",\\"password\\":\\"$REGISTRY_TOKEN_PSW\\"}}}" > /kaniko/.docker/config.json'
                            sh """
                                /kaniko/executor \
                                    --cleanup \
                                    --ignore-path=/busybox \
                                    -f `pwd`/docker/origin-ubuntu/Dockerfile \
                                    -c `pwd`/docker/origin-ubuntu \
                                    --cache=false \
                                    --build-arg UBUNTUVERSION=$UBUNTU_VERSION \
                                    --build-arg DIST=$UBUNTU_VERSION-ports \
                                    --build-arg VERSION=$VERSION \
                                    --build-arg REPO=$UBUNTU_REPO \
                                    --build-arg ARCH=arm64 \
                                    --destination $DOCKER_REPO/$UBUNTU_VERSION-arm64:$VERSION \
                                    --destination $DOCKER_REPO/$UBUNTU_VERSION-arm64:$GIT_COMMIT \
                                    ${env.RELEASE_OR_BRANCH == 'trunk' ? '--destination $DOCKER_REPO/$UBUNTU_VERSION-arm64:$ACTUAL_SVN_COMMIT' : ''} \
                                    --destination $DOCKER_REPO/$UBUNTU_VERSION-arm64:latest \
                                && mkdir -p /workspace
                            """
                        }
                    }
                }
            }
        }
        stage('Create Ubuntu multiarch image') {
            steps {
                container('manifest-tool') {
                    sh 'mkdir -p /root/.docker && echo "{\\"auths\\":{\\"$REGISTRY_URL\\":{\\"username\\":\\"$REGISTRY_TOKEN_USR\\",\\"password\\":\\"$REGISTRY_TOKEN_PSW\\"}}}" > /root/.docker/config.json'
                    sh """
                        /manifest-tool push from-args \
                            --platforms linux/arm64,linux/amd64 \
                            --template $DOCKER_REPO/$UBUNTU_VERSION-ARCH:$VERSION \
                            --target $DOCKER_REPO:$UBUNTU_VERSION-$VERSION
                        /manifest-tool push from-args \
                            --platforms linux/arm64,linux/amd64 \
                            --template $DOCKER_REPO/$UBUNTU_VERSION-ARCH:$GIT_COMMIT \
                            --target $DOCKER_REPO:$UBUNTU_VERSION-$GIT_COMMIT
                        ${env.RELEASE_OR_BRANCH == 'trunk' ? '/manifest-tool push from-args \
                            --platforms linux/arm64,linux/amd64 \
                            --template $DOCKER_REPO/$UBUNTU_VERSION-ARCH:$ACTUAL_SVN_COMMIT \
                            --target $DOCKER_REPO:$UBUNTU_VERSION-$ACTUAL_SVN_COMMIT' : ''}
                        /manifest-tool push from-args \
                            --platforms linux/arm64,linux/amd64 \
                            --template $DOCKER_REPO/$UBUNTU_VERSION-ARCH:latest \
                            --target $DOCKER_REPO:$UBUNTU_VERSION-latest
                    """
                }
            }
        }
        stage('Build Docker image') {
            parallel {
                stage('amd64') {
                    steps {
                        container('kaniko') {
                            sh 'echo "{\\"auths\\":{\\"$REGISTRY_URL\\":{\\"username\\":\\"$REGISTRY_TOKEN_USR\\",\\"password\\":\\"$REGISTRY_TOKEN_PSW\\"}}}" > /kaniko/.docker/config.json'
                            sh """
                                /kaniko/executor \
                                    --cleanup \
                                    --ignore-path=/busybox \
                                    -f `pwd`/docker/origin/Dockerfile \
                                    -c `pwd`/docker/origin \
                                    --cache=true \
                                    --cache-repo=$DOCKER_CACHE \
                                    --build-arg ALPINEVERSION=$ACTUAL_ALPINE_VERSION \
                                    --build-arg VERSION=$VERSION \
                                    --build-arg REPO=$REPO \
                                    --destination $DOCKER_REPO/amd64:$VERSION \
                                    --destination $DOCKER_REPO/amd64:$GIT_COMMIT \
                                    ${env.RELEASE_OR_BRANCH == 'trunk' ? '--destination $DOCKER_REPO/amd64:$ACTUAL_SVN_COMMIT' : ''} \
                                    --destination $DOCKER_REPO/amd64:latest \
                                && mkdir -p /workspace
                            """
                        }
                    }        
                }
                stage('arm64') {
                    agent {
                        kubernetes {
                            yamlFile 'kubernetesAgents-arm64.yaml'
                        }
                    }
                    steps {
                        container('kaniko-arm64') {
                            sh 'echo "{\\"auths\\":{\\"$REGISTRY_URL\\":{\\"username\\":\\"$REGISTRY_TOKEN_USR\\",\\"password\\":\\"$REGISTRY_TOKEN_PSW\\"}}}" > /kaniko/.docker/config.json'
                            sh """
                                /kaniko/executor \
                                    --cleanup \
                                    --ignore-path=/busybox \
                                    -f `pwd`/docker/origin/Dockerfile \
                                    -c `pwd`/docker/origin \
                                    --cache=true \
                                    --cache-repo=$DOCKER_CACHE \
                                    --build-arg ALPINEVERSION=$ACTUAL_ALPINE_VERSION \
                                    --build-arg VERSION=$VERSION \
                                    --build-arg REPO=$REPO \
                                    --destination $DOCKER_REPO/arm64:$VERSION \
                                    --destination $DOCKER_REPO/arm64:$GIT_COMMIT \
                                    ${env.RELEASE_OR_BRANCH == 'trunk' ? '--destination $DOCKER_REPO/arm64:$ACTUAL_SVN_COMMIT' : ''} \
                                    --destination $DOCKER_REPO/arm64:latest \
                                && mkdir -p /workspace
                            """
                        }
                    }
                }
            }
        }
        stage('Create multiarch image') {
            steps {
                container('manifest-tool') {
                    sh 'mkdir -p /root/.docker && echo "{\\"auths\\":{\\"$REGISTRY_URL\\":{\\"username\\":\\"$REGISTRY_TOKEN_USR\\",\\"password\\":\\"$REGISTRY_TOKEN_PSW\\"}}}" > /root/.docker/config.json'
                    sh """
                        /manifest-tool push from-args \
                            --platforms linux/arm64,linux/amd64 \
                            --template $DOCKER_REPO/ARCH:$VERSION \
                            --target $DOCKER_REPO:$VERSION
                        /manifest-tool push from-args \
                            --platforms linux/arm64,linux/amd64 \
                            --template $DOCKER_REPO/ARCH:$GIT_COMMIT \
                            --target $DOCKER_REPO:$GIT_COMMIT
                        ${env.RELEASE_OR_BRANCH == 'trunk' ? '/manifest-tool push from-args \
                            --platforms linux/arm64,linux/amd64 \
                            --template $DOCKER_REPO/ARCH:$ACTUAL_SVN_COMMIT \
                            --target $DOCKER_REPO:$ACTUAL_SVN_COMMIT' : ''}
                        /manifest-tool push from-args \
                            --platforms linux/arm64,linux/amd64 \
                            --template $DOCKER_REPO/ARCH:latest \
                            --target $DOCKER_REPO:latest
                    """
                }
            }
        }
        stage('Deploy to Kubernetes') {
            steps {
                container('helm') {
                    sh """
                        sed -i \
                            -e "s|tag: latest|tag: $VERSION|g" \
                            -e "s|repository: .*|repository: $DOCKER_REPO|g" \
                            chart/values.yaml
                        sed -i \
                            -e "s|version: 0.0.0|version: $VERSION|g" \
                            -e "s|appVersion: 0.0.0|appVersion: $VERSION|g" \
                            chart/Chart.yaml
                        helm --kubeconfig $KUBECONFIG \
                            upgrade \
                            --install \
                            --wait \
                            --timeout 60s \
                            --namespace $NAMESPACE \
                            --create-namespace \
                            --set licenseKey=$UspLicenseKey \
                            --set imagePullSecret.username=$REGISTRY_TOKEN_USR \
                            --set imagePullSecret.password=$REGISTRY_TOKEN_PSW \
                            --set imagePullSecret.secretName=gitlab-reg-secret \
                            --set imagePullSecret.registryURL=$REGISTRY_URL \
                            --set image.repository=$DOCKER_REPO \
                            --set image.tag=$VERSION \
                            --set env[0].name=REMOTE_PATH \
                            --set env[0].value=$REMOTE_PATH \
                            --set env[1].name=REMOTE_STORAGE_URL \
                            --set env[1].value=$REMOTE_STORAGE_URL \
                            --set env[2].name=S3_ACCESS_KEY \
                            --set env[2].value=$S3_KEY_USR \
                            --set env[3].name=S3_SECRET_KEY \
                            --set env[3].value=$S3_KEY_PSW \
                            --set env[4].name=S3_REGION \
                            --set env[4].value=$S3_REGION \
                            $RELEASE_NAME \
                            ./chart
                    """
                }
            }
        }
        stage('Test Deployment') {
            steps {
                sh "curl --silent --fail --show-error http://${NAME}.${NAMESPACE}.svc.k8s.unified-streaming.com/${REMOTE_PATH}/${TEST_FILENAME}/.mpd"
            }
        }
        stage('Publish Helm Chart') {
            steps {
                container('helm') {
                    sh '''
                        helm --kubeconfig $KUBECONFIG \
                            push \
                            ./chart \
                            $CHART_REPO
                    '''
                }
            }
        }
        stage('Publish to GitHub') {
            when {
                anyOf {
                    environment name: 'RELEASE_OR_BRANCH', value: 'beta'
                    environment name: 'RELEASE_OR_BRANCH', value: 'stable'
                }
            }
            steps {
                sh 'mkdir -p github'
                dir('github') {
                    git branch: env.RELEASE_OR_BRANCH, credentialsId: env.GITHUB_CREDENTIALS, url: env.GITHUB_REPO
                    sh 'rm -rf *'
                    sh 'cp -R ../docker .'
                    sh 'cp ../README.public.md ./README.md || cp ../README.md .'
                    sh 'cp ../my_use_case.yaml .'
                    sh 'cp ../unifiedstreaming-logo-black.png .'
                    sh 'sed -i -e "s|VERSION=1|VERSION=${VERSION}|g; s|http://artifact.internal.unified-streaming.com/last/apk/alpine/|${BETA_REPO}|g; s|ARG ALPINEVERSION=.*|ARG ALPINEVERSION=${ACTUAL_ALPINE_VERSION}|g" docker/origin/Dockerfile'
                    sh 'sed -i -e "s|ARG VERSION|ARG VERSION=${VERSION}|g; s|http://artifact.internal.unified-streaming.com/last/apt/|${UBUNTU_BETA_REPO}|g" docker/origin-ubuntu/Dockerfile'
                    sh 'git add .'
                    sh 'git config user.name "Unified Streaming"'
                    sh 'git config user.email "ops@unified-streaming.com"'
                    sh 'git commit -m "Publish $VERSION" || return 0'
                    sh "git remote set-url origin git@${env.GITHUB_REPO}"
                    sshagent (credentials: [env.GITHUB_CREDENTIALS]) {
                        script {
                            if (env.RELEASE_OR_BRANCH == 'stable') {
                                sh 'git tag $VERSION || git tag --force $VERSION && git push --delete origin refs/tags/$VERSION'
                            } else {
                                sh 'git tag $VERSION-beta || git tag --force $VERSION-beta && git push --delete origin refs/tags/$VERSION-beta'
                            }
                        }
                        sh "git push origin ${env.RELEASE_OR_BRANCH}"
                        sh 'git push origin --tags'
                    }
                }
            }
        }
        stage('Publish Docker image') {
            when {
                anyOf {
                    environment name: 'RELEASE_OR_BRANCH', value: 'beta'
                    environment name: 'RELEASE_OR_BRANCH', value: 'stable'
                }
            }
            steps {
                container('crane') {
                    sh 'crane auth login -u $REGISTRY_TOKEN_USR -p $REGISTRY_TOKEN_PSW $REGISTRY_URL'
                    sh 'crane auth login -u $DOCKER_HUB_REGISTRY_TOKEN_USR -p $DOCKER_HUB_REGISTRY_TOKEN_PSW $DOCKER_HUB_REGISTRY_URL'
                    script {
                        if (env.RELEASE_OR_BRANCH == 'stable') {
                            sh 'crane copy $DOCKER_REPO:$VERSION $DOCKER_HUB_REPO:$VERSION'
                            sh 'crane copy $DOCKER_REPO:$VERSION $DOCKER_HUB_REPO:latest'
                        } else {
                            sh 'crane copy $DOCKER_REPO:$VERSION $DOCKER_HUB_REPO:$VERSION-beta'
                        }
                    }
                    
                }
            }
        }
        stage('Update Docker Hub readme') {
            when {
                environment name: 'RELEASE_OR_BRANCH', value: 'stable'
            }
            steps {
                container('docker-pushrm') {
                    sh '''
                        export DOCKER_USER=$DOCKER_HUB_REGISTRY_TOKEN_USR
                        export DOCKER_PASS=$DOCKER_HUB_REGISTRY_TOKEN_PSW
                        /docker-pushrm --file ./github/README.md --debug $DOCKER_HUB_REPO
                    '''
                }
            }
        }
    }
    post {
        fixed {
            slackSend (color: '#00FF00', message: "FIXED: Job '${env.JOB_NAME} [${env.BUILD_NUMBER}]' (${env.BUILD_URL})")
        }
        failure {
            slackSend (color: '#FF0000', message: "FAILED: Job '${env.JOB_NAME} [${env.BUILD_NUMBER}]' (${env.BUILD_URL})")
        }
        success {
            container('helm') {
                sh '''
                    helm --kubeconfig $KUBECONFIG \
                        delete \
                        --namespace $NAMESPACE \
                        $RELEASE_NAME
                    kubectl delete namespace $NAMESPACE
                '''
            }
            script {
                if (env.RELEASE_OR_BRANCH == 'trunk') {
                    build job: 'demo/cpix-multiple-keys/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/keyrotation/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/features/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/vod2live/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/vod2live-audio-only/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/vod2live-av1/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'origin/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/remix-density/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/live/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/live/archive-cmaf', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/vod-evaluation/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'interops/ateme-scte-interop/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'interops/aws-elemental-live/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'demo/vod2live-scte35-gam/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false
                    build job: 'virtual-channel/trunk', parameters: [string(name: 'VERSION', value: "$VERSION"), string(name: 'SVN_COMMIT', value: "$ACTUAL_SVN_COMMIT")], wait: false                    
                }
                build job: 'base-images/remix-origin/trunk', parameters: [string(name: 'SVN_COMMIT', value: "$params.SVN_COMMIT"), string(name: 'RELEASE_TYPE', value: "$params.RELEASE_TYPE"), string(name: 'RELEASE_VERSION', value: "$params.RELEASE_VERSION"), string(name: 'ALPINEVERSION', value: "$params.ALPINEVERSION")], wait: false
            }
        }
    }
}


// set token for trigger based on branch, so only trunk branch actually gets triggered
def getTriggerToken() {
    if (BRANCH_NAME == 'trunk') {
        return 'mp4split'
    } else {
        return 'thisIsAnUglyHackToMakeSureItNeverActuallyTriggers'
    }
}
