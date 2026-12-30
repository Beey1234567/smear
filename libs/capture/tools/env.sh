# Starts what the measurements need, all of it private to them: a screen :77 without a window manager, and a sound server with a null device.
export W=$HOME/work
start_screen() { # WIDTHxHEIGHT
  [ -S /tmp/.X11-unix/X77 ] || nohup Xvfb :77 -screen 0 ${1:-1920x1080}x24 -nolisten tcp -ac > $W/xvfb.log 2>&1 < /dev/null &
  for i in $(seq 50); do [ -S /tmp/.X11-unix/X77 ] && break; sleep 0.1; done
}
start_sound() {
  export XDG_RUNTIME_DIR=$W/xdg PULSE_RUNTIME_PATH=$W/pa PULSE_STATE_PATH=$W/pa PULSE_CONFIG_PATH=$W/pa
  chmod 700 $W/xdg $W/pa
  [ -S $W/pa/native ] || nohup pulseaudio -n --daemonize=no --exit-idle-time=-1 --use-pid-file=no --realtime=no -L "module-native-protocol-unix socket=$W/pa/native auth-anonymous=1" -L "module-null-sink sink_name=bbtest rate=48000 channels=2" > $W/pulse.log 2>&1 < /dev/null &
  for i in $(seq 50); do [ -S $W/pa/native ] && break; sleep 0.1; done
  export PULSE_SERVER=unix:$W/pa/native
}
