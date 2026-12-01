# Homebrew formula for Vu, written by packaging/homebrew/formula.sh for each release.
#   brew tap vu0tran/vu https://github.com/vu0tran/vu && brew install vu0tran/vu/vu
# Vu builds programs through a C compiler (on macOS, the Command Line Tools'); libomp is for par
# loops and OpenSSL for TLS.
class Vu < Formula
  desc "Compiled, memory-safe language with Python-style syntax that compiles to C"
  homepage "https://vulang.org"
  license "MIT"
  version "0.4.0"

  on_macos do
    depends_on arch: :arm64
    depends_on "libomp"
    depends_on "openssl@3"
    url "https://github.com/vu0tran/vu/releases/download/v0.4.0/vu-0.4.0-macos-arm64.tar.gz"
    sha256 "c4f37b8d7680d5f178be4701b45a079406a1d28c1c533cbda22ccc2352b43b41"
  end

  on_linux do
    depends_on "openssl@3"
    on_intel do
      url "https://github.com/vu0tran/vu/releases/download/v0.4.0/vu-0.4.0-linux-x64.tar.gz"
      sha256 "7c398b4e6be7fc67040f1b08c5ba6528460fb931748715e0f22ea75dba624167"
    end
    on_arm do
      url "https://github.com/vu0tran/vu/releases/download/v0.4.0/vu-0.4.0-linux-arm64.tar.gz"
      sha256 "b1918348697b983929717718d9dab33440a0ceaffef0a28346988b63b0f91224"
    end
  end

  def install
    libexec.install Dir["*"]
    # a script, not a link: vuc finds std/ next to its own folder
    (bin/"vu").write <<~SH
      #!/bin/sh
      exec "#{libexec}/compiler/vuc" "$@"
    SH
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/vu version")
    (testpath/"hello.vu").write "fn main():\n  print(\"hello\")\n"
    assert_equal "hello\n", shell_output("#{bin}/vu run #{testpath}/hello.vu")
  end
end
