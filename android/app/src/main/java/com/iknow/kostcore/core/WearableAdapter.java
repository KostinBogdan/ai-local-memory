package com.iknow.kostcore.core;

import java.util.*;
/** Capability contract: future SDK implementations must expose only verified capabilities for the connected device. */
public interface WearableAdapter {
    enum Capability { COMMAND_PARSER, SHORT_CARD, SYNTHETIC_PHOTO, PHONE_CAMERA_INTENT, WEARABLE_CAMERA, WEARABLE_AUDIO, WEARABLE_DISPLAY }
    String id();
    String label();
    String status();
    Set<Capability> capabilities();
    default boolean supports(Capability c){return capabilities().contains(c);}
    default LocalWorkspace.Attachment syntheticPhoto(LocalWorkspace w){throw new UnsupportedOperationException("Capability unavailable");}

    static WearableAdapter phone(boolean camera){return new Base("phone","Телефон","Локальный режим; очки не требуются",camera?
        EnumSet.of(Capability.COMMAND_PARSER,Capability.SHORT_CARD,Capability.PHONE_CAMERA_INTENT):
        EnumSet.of(Capability.COMMAND_PARSER,Capability.SHORT_CARD));}
    static WearableAdapter simulation(){return new Base("sim","Симулятор очков","Синтетическое устройство; нет соединения",EnumSet.of(Capability.COMMAND_PARSER,Capability.SHORT_CARD,Capability.SYNTHETIC_PHOTO)){
        @Override public LocalWorkspace.Attachment syntheticPhoto(LocalWorkspace w){return w.add("synthetic-frame.jpg","image/jpeg",0,LocalWorkspace.Origin.SIMULATOR);}
    };}
    // No SDK, connection, permission request, or capture in these placeholder adapters.
    static WearableAdapter metaPending(){return new Base("meta","Ray-Ban Meta / DAT","Не подключено: требуется официальный SDK, модель, pairing, разрешения и device test",EnumSet.noneOf(Capability.class));}
    static WearableAdapter xrPending(){return new Base("xr","Android XR / очки","Не подключено: требуется совместимое устройство и проверенный Jetpack XR адаптер",EnumSet.noneOf(Capability.class));}
    class Base implements WearableAdapter {
        private final String id,label,status;private final Set<Capability> caps;
        Base(String i,String l,String s,EnumSet<Capability> c){id=i;label=l;status=s;caps=Collections.unmodifiableSet(EnumSet.copyOf(c));}
        public String id(){return id;} public String label(){return label;} public String status(){return status;} public Set<Capability> capabilities(){return caps;}
    }
}
