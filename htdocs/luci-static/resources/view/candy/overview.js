'use strict';
'require view';
'require dom';
'require poll';
'require fs';
'require ui';
'require uci';
'require candy.common as candy';

function text(value) {
	if (value === undefined || value === null || value === '')
		return '-';

	return String(value);
}

function badge(running) {
	return E('span', {
		'class': 'label ' + (running ? 'success' : 'important')
	}, [ running ? _('Running') : _('Stopped') ]);
}

function row(label, value) {
	return E('tr', { 'class': 'tr' }, [
		E('td', { 'class': 'td', 'width': '34%' }, [ label ]),
		E('td', { 'class': 'td' }, [ value ])
	]);
}

return view.extend({
	load: function() {
		return Promise.all([
			uci.load('candy'),
			candy.serviceState(),
			candy.readStatus(),
			candy.readLog()
		]);
	},

	render: function(data) {
		var enabled = uci.get('candy', 'main', 'enabled') === '1';

		this.statusBody = E('tbody', {}, []);
		this.logView = E('pre', {
			'style': 'max-height:360px;overflow:auto;white-space:pre-wrap;word-break:break-all;margin:0;'
		}, [ data[3] || _('No log output yet.') ]);

		this.buttons = {
			start: E('button', {
				'class': 'btn cbi-button cbi-button-apply',
				'click': L.bind(function() { return this.runAction('start'); }, this)
			}, [ _('Start') ]),
			stop: E('button', {
				'class': 'btn cbi-button cbi-button-negative',
				'click': L.bind(function() { return this.runAction('stop'); }, this)
			}, [ _('Stop') ]),
			restart: E('button', {
				'class': 'btn cbi-button cbi-button-action',
				'click': L.bind(function() { return this.runAction('restart'); }, this)
			}, [ _('Restart') ])
		};

		var actions = E('div', { 'class': 'cbi-page-actions' }, [
			this.buttons.start,
			this.buttons.stop,
			this.buttons.restart,
			E('a', {
				'class': 'btn cbi-button',
				'href': L.url('admin/services/candy/settings')
			}, [ _('Settings') ])
		]);

		this.renderStatus(data[1], data[2], enabled);
		poll.add(L.bind(this.refresh, this), 5);

		return E('div', { 'class': 'cbi-map' }, [
			E('h2', {}, [ _('Candy Go') ]),
			E('div', { 'class': 'cbi-map-descr' }, [
				_('Runtime status of the candy-go mesh VPN client.')
			]),
			E('div', { 'class': 'cbi-section' }, [
				E('table', { 'class': 'table' }, [ this.statusBody ])
			]),
			actions,
			E('div', { 'class': 'cbi-section' }, [
				E('h3', {}, [ _('Recent log') ]),
				E('div', { 'class': 'cbi-section-descr' }, [
					_('Last 200 lines from /var/log/candy/app.log.')
				]),
				this.logView
			])
		]);
	},

	renderStatus: function(state, status, enabled) {
		var running = !!(state && state.running);
		var rows = [
			row(_('Service'), badge(running)),
			row(_('Start on boot'), enabled ? _('Enabled') : _('Disabled'))
		];

		if (!running) {
			rows.push(row(_('Hint'), _('The client is not running. Configure it and press Start.')));
		}
		else {
			status = status || {};

			rows.push(row(_('Uptime'), candy.formatDuration((state && state.uptime) || status.uptime)));
			rows.push(row(_('Tunnel address'), text(status.cidr || status.address)));
			rows.push(row(_('Interface'), text(status.interface)));
			rows.push(row(_('Signaling server'), text(status.websocket)));
			rows.push(row(_('TLS verification'), status.insecure_tls ? _('Skipped') : _('Enabled')));
			rows.push(row(_('Tunnel mode'), status.tun ? _('Static') : _('DHCP')));
			rows.push(row(_('Virtual MAC'), text(status.vmac)));
			rows.push(row(_('MTU'), text(status.mtu)));
			rows.push(row(_('WebSocket connections'), text(status.connections)));
			rows.push(row(_('Relay data connections'), text(status.data_connections)));
			rows.push(row(_('Peers'), _('%d / %d connected').format(status.peers_connected || 0, status.peers || 0)));
			rows.push(row(_('Version'), text(status.version)));
			rows.push(row(_('PID'), text((state && state.pid) || status.pid)));
			rows.push(row(_('Started at'), text(candy.formatDate(status.started_at))));
		}

		dom.content(this.statusBody, rows);

		if (this.buttons) {
			this.buttons.start.disabled = running;
			this.buttons.stop.disabled = !running;
			this.buttons.restart.disabled = !running;
		}
	},

	refresh: function() {
		var self = this;

		return Promise.all([
			candy.serviceState(),
			candy.readStatus(),
			candy.readLog(),
			uci.load('candy').then(function() {
				return uci.get('candy', 'main', 'enabled') === '1';
			})
		]).then(function(result) {
			self.renderStatus(result[0], result[1], result[3]);
			self.logView.textContent = result[2] || _('No log output yet.');
		}).catch(function() {});
	},

	runAction: function(action) {
		var self = this;

		this.buttons.start.disabled = true;
		this.buttons.stop.disabled = true;
		this.buttons.restart.disabled = true;

		return fs.exec(candy.INIT_SCRIPT, [ action ]).then(function(result) {
			if (result && result.code)
				throw new Error(((result.stderr || result.stdout || '') + '').trim() || _('Command failed'));

			return new Promise(function(resolve) {
				window.setTimeout(resolve, 1200);
			});
		}).then(function() {
			return self.refresh();
		}).catch(function(err) {
			ui.addNotification(null, E('p', {}, [ err.message ]), 'error');
			return self.refresh();
		});
	}
});
