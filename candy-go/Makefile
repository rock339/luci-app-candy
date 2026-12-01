#
# candy-go for OpenWrt
#
# Builds the candy-go mesh VPN client from upstream source and installs the
# procd init script and UCI configuration consumed by luci-app-candy.
#
include $(TOPDIR)/rules.mk

PKG_NAME:=candy-go
PKG_VERSION:=0.2.1
PKG_RELEASE:=1

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/rock339/candy-go.git
PKG_SOURCE_VERSION:=44b94e42df0885f3a2b61ea10e0404dc7cc472cc
PKG_MIRROR_HASH:=skip

PKG_LICENSE:=GPL-3.0-or-later
PKG_LICENSE_FILES:=LICENSE
PKG_MAINTAINER:=rock339

PKG_BUILD_DEPENDS:=golang/host
PKG_BUILD_PARALLEL:=1
PKG_USE_MIPS16:=0

GO_PKG:=github.com/rock339/candy-go
GO_PKG_BUILD_PKG:=./cmd/candy
GO_PKG_LDFLAGS_X:=github.com/rock339/candy-go/internal/version.Version=$(PKG_VERSION)

include $(INCLUDE_DIR)/package.mk
include $(TOPDIR)/feeds/packages/lang/golang/golang-package.mk

define Package/candy-go
  SECTION:=net
  CATEGORY:=Network
  TITLE:=Candy Go mesh VPN client
  URL:=https://github.com/rock339/candy-go
  DEPENDS:=+kmod-tun
endef

define Package/candy-go/description
  Candy Go is a pure Go client for the candy mesh VPN. The server side is
  provided by cacao. This package installs the client binary, a procd init
  script and the UCI configuration used by luci-app-candy.
endef

define Package/candy-go/conffiles
/etc/config/candy
endef

define Package/candy-go/postinst
#!/bin/sh
[ -n "$${IPKG_INSTROOT}" ] || chmod 0600 /etc/config/candy
exit 0
endef

define Package/candy-go/postrm
#!/bin/sh
[ -n "$${IPKG_INSTROOT}" ] && exit 0
uci -q delete firewall.candy && {
	uci commit firewall
	/etc/init.d/firewall reload >/dev/null 2>&1
}
exit 0
endef

define Package/candy-go/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) $(GO_PKG_BUILD_BIN_DIR)/candy $(1)/usr/bin/candy-go
	$(INSTALL_DIR) $(1)/usr/libexec
	$(INSTALL_BIN) ./files/candy-firewall $(1)/usr/libexec/candy-firewall
	$(INSTALL_DIR) $(1)/etc/init.d
	$(INSTALL_BIN) ./files/candy.init $(1)/etc/init.d/candy
	$(INSTALL_DIR) $(1)/etc/config
	$(INSTALL_CONF) ./files/candy.config $(1)/etc/config/candy
	$(INSTALL_DIR) $(1)/etc/uci-defaults
	$(INSTALL_BIN) ./files/candy.uci-defaults $(1)/etc/uci-defaults/99-candy-go
endef

$(eval $(call BuildPackage,candy-go))
