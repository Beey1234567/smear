class Smear < Formula
  desc "Convert and inspect audio and video with FFmpeg-compatible arguments"
  homepage "https://github.com/alecharmon/smear"
  version "0.1.0"
  license "MIT"

  on_macos do
    url "https://github.com/alecharmon/smear/releases/download/v#{version}/smear-macos-arm64.tar.gz"
    sha256 "7eef3775334e51cbfbd7917f7d38593ce2990e9ca2f0ab269d9e2d87cb6d922d"

    depends_on arch: :arm64
    depends_on macos: :sequoia
  end

  on_linux do
    url "https://github.com/alecharmon/smear/releases/download/v#{version}/smear-linux-x86_64.tar.gz"
    sha256 "0a4447f9ce416a08e56fd7d7bf7e5f71f4d4000358f03e226e076ddd1c2b1ad2"

    depends_on arch: :x86_64
  end

  def install
    odie "smear requires AVX2 on Linux" if OS.linux? && !Hardware::CPU.avx2?

    bin.install "smear"
    bin.install "smear-tls" if OS.linux?
    bin.install_symlink "smear" => "smear-probe"
    doc.install "HELP.txt", "THIRD_PARTY_NOTICES.md", *Dir["BLOOD-*"]
  end

  def caveats
    <<~EOS
      Run smear --skill to read the bundled agent skill.
      For fallback on unsupported commands, install FFmpeg separately with brew install ffmpeg.
    EOS
  end

  test do
    assert_equal "smear", shell_output("#{bin}/smear --skills").strip
    assert_match "name: smear", shell_output("#{bin}/smear --skill")
    # One tenth of a second of mono PCM at 8 kHz.
    wave = ["RIFF", 1636, "WAVEfmt ", 16, 1, 1, 8000, 16000, 2, 16, "data", 1600]
    (testpath/"tone.wav").binwrite(wave.pack("a4Va8VvvVVvva4V") + ("\0" * 1600))
    ENV["PATH"] = testpath.to_s
    system bin/"smear", "-v", "error", "-i", "tone.wav", "out.flac"
    assert_equal "flac", shell_output("#{bin}/smear-probe -v error -show_entries stream=codec_name " \
                                      "-of csv=p=0 out.flac").strip
  end
end
