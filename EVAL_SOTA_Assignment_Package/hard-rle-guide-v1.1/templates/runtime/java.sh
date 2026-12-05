#!/bin/sh
# Installs everything the app needs outside /app: here, a JDK and Maven. The environment image
# and the verifier image both run this file, so the agent's code and the task check build with
# the same pinned toolchain. Maven's repository is /app/.m2/repository, filled once by the
# Dockerfile's fetch step, so dependencies and plugins reach the verifier with /app. The global
# settings.xml below is read by every mvn run whatever its environment: that repository, offline.
# settings-fetch.xml is the same without offline, for the Dockerfile's fetch step alone.
# That step, after `COPY app /app`, is one full build and a clean, so every plugin is cached:
#   RUN cd /app && mvn -B -q -gs /usr/local/maven/conf/settings-fetch.xml package clean
# Offline builds never write to /app/.m2. They do write /app/target, which is collected with
# /app: a safety check that reads /app should expect build output there.
# Pin the versions and checksums from adoptium.net and repo.maven.apache.org.
set -eu
JDK=21.0.5_11
MAVEN=3.9.9
MAVEN_SHA512=a555254d6b53d267965a3404ecb14e53c3827c09c3b94b5678835887ab404556bfaf78dcfe03ba76fa2508649dca8531c74bca4d5846513522404d48e8c4ac8b
case "$(dpkg --print-architecture)" in
  amd64) ARCH=x64;     JDK_SHA256=3c654d98404c073b8a7e66bffb27f4ae3e7ede47d13284c132d40a83144bfd8c ;;
  arm64) ARCH=aarch64; JDK_SHA256=6482639ed9fd22aa2e704cc366848b1b3e1586d2bf1213869c43e80bca58fe5c ;;
esac
python3 - "$JDK" "$ARCH" "$JDK_SHA256" "$MAVEN" "$MAVEN_SHA512" <<'PY'
import hashlib, sys, urllib.request
jdk, arch, jdk_sha, maven, maven_sha = sys.argv[1:]
tag = jdk.replace("_", "%2B")
for url, algo, want, out in [
    (f"https://github.com/adoptium/temurin21-binaries/releases/download/jdk-{tag}/"
     f"OpenJDK21U-jdk_{arch}_linux_hotspot_{jdk}.tar.gz", "sha256", jdk_sha, "/tmp/jdk.tar.gz"),
    (f"https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/{maven}/"
     f"apache-maven-{maven}-bin.tar.gz", "sha512", maven_sha, "/tmp/maven.tar.gz")]:
    data = urllib.request.urlopen(url, timeout=600).read()
    assert hashlib.new(algo, data).hexdigest() == want, f"{algo} mismatch for {url}"
    open(out, "wb").write(data)
PY
mkdir -p /usr/local/jdk /usr/local/maven
tar -xzf /tmp/jdk.tar.gz -C /usr/local/jdk --strip-components=1 --no-same-owner
tar -xzf /tmp/maven.tar.gz -C /usr/local/maven --strip-components=1 --no-same-owner
rm /tmp/jdk.tar.gz /tmp/maven.tar.gz
ln -sf /usr/local/jdk/bin/java /usr/local/jdk/bin/javac /usr/local/jdk/bin/jar /usr/local/maven/bin/mvn /usr/local/bin/
REPO='<localRepository>/app/.m2/repository</localRepository>'
printf '<settings>%s<offline>true</offline></settings>\n' "$REPO" > /usr/local/maven/conf/settings.xml
printf '<settings>%s</settings>\n' "$REPO" > /usr/local/maven/conf/settings-fetch.xml
java -version 2>&1 | head -1
mvn -v | head -1
