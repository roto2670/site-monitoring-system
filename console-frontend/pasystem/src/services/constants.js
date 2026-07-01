window.CONSTANTS = {
    IS_DEV: false,
    CAST_TYPE: {
        //TODO: If necessary, add and use the type.
        RESERVE: '4'
    },
    URL: {
        CONSOLE: '',
        BASE_IMG: 'static/imgs/',
        TEST_URL: 'http://127.0.0.1:5561', // local dev only
        PA: 'http://YOUR_PA_HOST:PORT' // configure via deployment env
    },
    TOP_BUTTON_TYPE: {
        PLUS: 'plus',
        MINUS: 'minus',
        FILTER: 'filter',
        SOUND_SET_UP: 'sound_set_up',
        GROUP_SET_UP: 'group_set_up',
        // BROADCAST: 'broadcast',
        // SCHEDULED_BROADCAST: 'scheduled_broadcast',
        RESERVE: 'reserve'
    },
    EVENT_TYPE: {
        ADDED: 'added',
        UPDATED: 'updated',
        REMOVED: 'removed',
        UPDATE_ALARM_LIST: 'update_alarm_list',
        UPDATE_GROUP_LIST: 'update_group_list',
        UPDATE_RESERVE_LIST: 'update_reserve_list',
        UPDATE_STREAMING_STATUS: 'update_streaming_status',
        FAILED_LIST : 'failed_list',
        UPDATE_PLAY_LIST : 'update_play_list',
        FILE_NONE : 'file_none'
    },
    PLAY_STATUS: {
        READY_FOR_STREAM: 0,
        MY_STREAM: 1,
        OTHER_STREAM: 2
    },
    PRODUCT_KIND: {
        SPEAKER: "speaker"
    },
    REQUEST_TYPE: {
        SUBSCRIBE: "subscribe",
        UNSUBSCRIBE: "unsubscribe",
        GET_DATA: "get_data",
        UPDATE_DATA: "update_data",
        GET_ALARM_LIST: 'get_alarm_list',
        SET_ALARM_LIST: 'set_alarm_list'
    },
    CONTEXT_MENU_TYPE: {
        SET: 'set',
        CHANGE: 'change',
        REMOVE: 'remove'
    },
    MICROPHONE_ACCESS_STATE: {
        ALREADY_GRANT: 'granted',
        NEED_REQUIRED: 'prompt',
        DENIED: 'denied'
    },
    LIST_TYPE: {
        SOUND: 0,
        SPEAKER: 1
    },
    RESERVE_TYPE: {
        SCHEDULED_BROADCAST: 'scheduled',
        GROUP: 'group',
        SOUND: 'sound',
        RESERVE_TIME: 'reserve_time'
    }
};
if (window.CONSTANTS.IS_DEV) {
    // configure via deployment env
    window.CONSTANTS.URL.CONSOLE = 'http://YOUR_CONSOLE_HOST:PORT';
    window.CONSTANTS.URL.PA = 'http://127.0.0.1:5561'; // local dev fallback
}
