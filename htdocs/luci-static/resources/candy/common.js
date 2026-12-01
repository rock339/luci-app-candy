'use strict';
'require fs';
'require rpc';
'require uci';

var STATUS_PATH = '/var/run/candy/status.json';
var LOG_HELPER = '/usr/libexec/candy-logtail';
var INIT_SCRIPT = '/etc/init.d/candy';
var SERVICE_NAME = 'candy';

var callServiceList = rpc.declare({
	object: 'service',
	method: 'list',
	params: [ 'name' ],
	expect: { '': {} }
});

function serviceState() {
	return callServiceList(SERVICE_NAME).then(function(reply) {
		var service = reply ? reply[SERVICE_NAME] : null;
		var instances = (service && service.instances) || {};
		var state = { running: false, pid: 0, uptime: 0 };

		Object.keys(instances).forEach(function(key) {
			var instance = instances[key];

			if (instance && instance.running && !state.running) {
				state.running = true;
				state.pid = instance.pid || 0;
				state.uptime = instance.uptime || 0;
			}
		});

		return state;
	}).catch(function() {
		return { running: false, pid: 0, uptime: 0 };
	});
}

function readStatus() {
	return fs.read(STATUS_PATH).then(function(text) {
		try {
			return JSON.parse(text);
		}
		catch (err) {
			return null;
		}
	}).catch(function() {
		return null;
	});
}

function readLog() {
	return fs.exec(LOG_HELPER, [ '200' ]).then(function(result) {
		return (result && result.stdout) ? result.stdout : '';
	}).catch(function() {
		return '';
	});
}

function formatDuration(seconds) {
	var value = Math.max(0, parseInt(seconds, 10) || 0);
	var days = Math.floor(value / 86400);
	var hours = Math.floor((value % 86400) / 3600);
	var minutes = Math.floor((value % 3600) / 60);
	var rest = value % 60;

	if (days > 0)
		return '%dd %dh %dm'.format(days, hours, minutes);
	if (hours > 0)
		return '%dh %dm'.format(hours, minutes);
	if (minutes > 0)
		return '%dm %ds'.format(minutes, rest);

	return '%ds'.format(rest);
}

function formatDate(value) {
	var date = new Date(value);

	if (isNaN(date.getTime()))
		return '';

	return date.toLocaleString();
}

function readOption(name, fallback) {
	var value = uci.get('candy', 'main', name);

	if (value === undefined || value === null || value === '')
		return fallback;

	return value;
}

return {
	STATUS_PATH: STATUS_PATH,
	INIT_SCRIPT: INIT_SCRIPT,
	serviceState: serviceState,
	readStatus: readStatus,
	readLog: readLog,
	readOption: readOption,
	formatDuration: formatDuration,
	formatDate: formatDate
};
