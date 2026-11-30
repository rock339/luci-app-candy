'use strict';
'require view';
'require form';
'require uci';

return view.extend({
	load: function() {
		return uci.load('candy');
	},

	render: function() {
		var m, s, o;

		m = new form.Map('candy', _('Candy Go'),
			_('Configure the candy-go mesh VPN client. The server side is provided by cacao.'));

		s = m.section(form.NamedSection, 'main', 'candy', _('Client'));
		s.tab('basic', _('Basic'));
		s.tab('advanced', _('Advanced'));

		o = s.taboption('basic', form.Flag, 'enabled', _('Enable'),
			_('Start candy-go automatically and keep it running.'));
		o.default = '0';
		o.rmempty = false;

		o = s.taboption('basic', form.Value, 'websocket', _('Signaling server'),
			_('WebSocket address of the cacao server, for example wss://canets.org/username.'));
		o.placeholder = 'wss://canets.org/username';
		o.rmempty = false;
		o.validate = function(section_id, value) {
			if (!/^wss?:\/\/\S+$/.test(value || ''))
				return _('Invalid WebSocket address. It must start with ws:// or wss://.');

			return true;
		};

		o = s.taboption('basic', form.Value, 'password', _('Password'),
			_('Shared password used for authentication and peer-to-peer encryption.'));
		o.password = true;
		o.rmempty = true;

		o = s.taboption('basic', form.Value, 'name', _('Interface suffix'),
			_('The TUN interface is named candy-<suffix>. Leave empty to use "candy".'));
		o.placeholder = 'home';
		o.rmempty = true;
		o.validate = function(section_id, value) {
			if (value && !/^[A-Za-z0-9_-]{1,9}$/.test(value))
				return _('Use 1-9 letters, digits, "-" or "_".');

			return true;
		};

		o = s.taboption('basic', form.Value, 'tun', _('Static tunnel address'),
			_('CIDR address, for example 192.168.202.1/24. Leave empty to request an address from the server (DHCP).'));
		o.placeholder = '192.168.202.1/24';
		o.datatype = 'cidr4';
		o.rmempty = true;

		o = s.taboption('basic', form.Value, 'mtu', _('MTU'),
			_('MTU of the TUN interface.'));
		o.datatype = 'range(576,9000)';
		o.default = '1400';
		o.rmempty = false;

		o = s.taboption('basic', form.ListValue, 'connections', _('WebSocket connections'),
			_('Number of signaling connections used for relayed traffic.'));
		for (var i = 1; i <= 8; i++)
			o.value(String(i));
		o.default = '1';
		o.rmempty = false;

		o = s.taboption('advanced', form.Value, 'stun', _('STUN server'),
			_('URI used for NAT traversal, for example stun://stun.canets.org.'));
		o.placeholder = 'stun://stun.canets.org';
		o.rmempty = true;
		o.validate = function(section_id, value) {
			if (value && !/^stun:\/\/\S+$/.test(value))
				return _('Invalid STUN URI. It must start with stun://.');

			return true;
		};

		o = s.taboption('advanced', form.Value, 'discovery', _('Discovery interval'),
			_('Periodic peer discovery interval in seconds. 0 disables it.'));
		o.datatype = 'range(0,86400)';
		o.default = '0';
		o.rmempty = false;

		o = s.taboption('advanced', form.Value, 'route', _('Relay route cost'),
			_('Relay routing cost. 0 disables relaying.'));
		o.datatype = 'range(0,1000)';
		o.default = '0';
		o.rmempty = false;

		o = s.taboption('advanced', form.Value, 'port', _('P2P UDP port'),
			_('Local UDP port used for peer-to-peer traffic. 0 lets the kernel choose a port.'));
		o.datatype = 'port';
		o.default = '0';
		o.rmempty = false;

		o = s.taboption('advanced', form.Value, 'localhost', _('Local IPv4 address'),
			_('IPv4 address used for peering. Leave empty to detect it automatically.'));
		o.datatype = 'ip4addr';
		o.rmempty = true;

		o = s.taboption('advanced', form.Flag, 'insecure', _('Skip TLS verification'),
			_('Disable certificate verification for wss://. Only use this for debugging.'));
		o.default = '0';
		o.rmempty = false;

		o = s.taboption('advanced', form.Value, 'ca', _('CA certificate file'),
			_('PEM CA bundle used to verify wss:// servers, for example /etc/candy-ca.pem.'));
		o.placeholder = '/etc/candy-ca.pem';
		o.rmempty = true;
		o.validate = function(section_id, value) {
			if (value && value.charAt(0) !== '/')
				return _('Use an absolute path.');

			return true;
		};

		o = s.taboption('advanced', form.Flag, 'strict', _('Strict packet checks'),
			_('Drop packets whose source or destination is outside the tunnel network.'));
		o.default = '0';
		o.rmempty = false;

		o = s.taboption('advanced', form.Flag, 'debug', _('Debug logging'),
			_('Write verbose debug messages to /var/log/candy/app.log.'));
		o.default = '0';
		o.rmempty = false;

		return m.render();
	}
});
