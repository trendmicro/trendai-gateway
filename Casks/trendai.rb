cask "trendai" do
  arch arm: "arm64", intel: "amd64"

  version "0.2.68"
  sha256 arm:   "4090ca77881a2995958068b6a42be8297cc8fb59dde87e15757ddf62c456850f",
         intel: "aaa42dc1f0f46013e05faa3d12864c28b9823cbedc45d5283763bcc0e1fce4ad"

  url "https://github.com/trendmicro/trendai-gateway/releases/download/v#{version}/trendai_darwin_#{arch}.tar.gz"
  name "trendai"
  desc "CLI for Trend AI Gateway"
  homepage "https://github.com/trendmicro/trendai-gateway"

  binary "trendai"
end
