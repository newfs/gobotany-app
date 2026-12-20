requirejs.config({
    baseUrl: '/static/scripts',
    paths: {
        'bridge': 'bridge',
        'dkey': 'dkey',
        'lib': 'lib',
        'mapping': 'mapping',
        'markerclusterer': 'lib/googlemaps.markerclustererplus.1.2.10.dist.index.min',
        'plantpreview': 'plantpreview',
        'plantshare': 'plantshare',
        'simplekey': 'simplekey',
        'site': 'site',
        'taxa': 'taxa',
        'util': 'util'
    },
    shim: {
        'markerclusterer': {
            exports: "MarkerClusterer"
        }
    }
});
