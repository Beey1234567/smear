#!/bin/bash
# Makes a certificate authority for the tests and server certificates: a right one for media.test, and wrong ones.
# Usage: certs.sh DIR
set -eu
cd "$1"
ca() { openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 30 -subj "/CN=$2" -keyout "$1.key" -out "$1.pem" 2>/dev/null; }
leaf() { # name, subject name, authority, days, first day
  openssl req -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj "/CN=$2" -keyout "$1.key" -out "$1.csr" 2>/dev/null
  openssl x509 -req -in "$1.csr" -CA "$3.pem" -CAkey "$3.key" -CAcreateserial -days "$4" -out "$1.pem" \
    -extfile <(echo "subjectAltName=$5") 2>/dev/null
}
ca ca "bbnet test authority"
ca stranger "an authority nobody trusts"
leaf good media.test ca 20 "DNS:media.test,IP:10.77.0.1,DNS:localhost,IP:127.0.0.1"
leaf wrong_name somewhere.test ca 20 "DNS:somewhere.test"
leaf untrusted media.test stranger 20 "DNS:media.test"
# Ended yesterday.
openssl req -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj "/CN=media.test" -keyout expired.key -out expired.csr 2>/dev/null
mkdir -p old && : > old/index && echo 01 > old/serial
cat > old/ca.conf <<C
[ca]
default_ca=a
[a]
dir=old
database=old/index
serial=old/serial
new_certs_dir=old
default_md=sha256
policy=p
[p]
commonName=supplied
[x]
subjectAltName=DNS:media.test,DNS:localhost
C
openssl ca -batch -config old/ca.conf -extensions x -cert ca.pem -keyfile ca.key -in expired.csr -out expired.pem \
  -startdate 20200101000000Z -enddate 20200201000000Z -notext 2>/dev/null
