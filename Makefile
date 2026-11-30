#
# luci-app-candy
#
include $(TOPDIR)/rules.mk

PKG_VERSION:=0.1.5
PKG_RELEASE:=1

LUCI_NAME:=luci-app-candy
LUCI_TITLE:=LuCI support for Candy Go
LUCI_DESCRIPTION:=Web interface for the candy-go mesh VPN client.
LUCI_DEPENDS:=+luci-base +candy-go
LUCI_PKGARCH:=all
LUCI_URL:=https://github.com/rock339/luci-app-candy

PKG_LICENSE:=GPL-3.0-or-later
PKG_MAINTAINER:=rock339

include $(TOPDIR)/feeds/luci/luci.mk

# call BuildPackage - OpenWrt buildroot signature
