#!/usr/bin/env bash
D=$HOME/.cache/df-patches/veh-bike18/scripts
O=$1
shift
mkdir -p $O
S="$D/shot.sh $O"
K=${K:-38}
M="DF_MAP=construction DF_CAR=$K"
for v in ${@:-q34 side steer rider riderq race}; do
	case $v in
		q34) $S q34 $M DF_CARDIST=4.0 DF_CARTURN=2.3 & ;;
		side) $S side $M DF_CARDIST=3.6 DF_CARTURN=1.571 & ;;
		rear) $S rear $M DF_CARDIST=4.0 DF_CARTURN=0.75 & ;;
		front) $S front $M DF_CARDIST=4.0 DF_CARTURN=3.14 & ;;
		near) $S near $M DF_CARDIST=1.4 DF_CARTURN=2.1 & ;;
		steer) $S steer $M DF_CARDIST=3.6 DF_CARTURN=2.6 DF_CARSTEER=0.45 & ;;
		rider) SHOTAT=60 $S rider DF_MAP=construction DF_CAR=$K DF_DRIVE=$K DF_LOOK=1 DF_RCAM=2.6 DF_RFWD=0.6 & ;;
		riderq) SHOTAT=60 $S riderq DF_MAP=construction DF_CAR=$K DF_DRIVE=$K DF_LOOK=1 DF_RCAM=2.0 DF_RFWD=1.9 & ;;
		race) SHOTAT=400 $S race DF_MAP=mesa DF_RACE_CAR=$K DF_RACE_LAPS=3 DF_RACE_DEV=1 & ;;
		thumbs) SHOTAT=200 $S thumbs DF_THUMBS=/home/siduck/ssd/bike18/thumbs & ;;
	esac
done
wait
